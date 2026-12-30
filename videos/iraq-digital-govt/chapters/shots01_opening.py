"""Chapter 1 (S01–S08) — Ground-up Animated RTL Documentary Rebuild.

Every shot is composed cleanly on `RTLGrid` within strict 10% margins /
80% safe content width (`SAFE_CONTENT_WIDTH = 11.38`), pairing concrete
2D/3D visual objects anchored to «وزارة الاقتصاد الرقمي» with continuous,
multi-layered Manim animations via `ShotMotionController`.
"""
from __future__ import annotations

import math
from functools import partial

from episode_facts import (
    CABINET_DECISION_AR,
    GTMI_IRAQ_SCORE,
    GTMI_JORDAN_SCORE,
    GTMI_JORDAN_SCORE_AR,
    GTMI_SAUDI_SCORE,
    GTMI_SAUDI_SCORE_AR,
)
from manim import (
    BOLD,
    DOWN,
    LEFT,
    NORMAL,
    ORIGIN,
    PI,
    RIGHT,
    UP,
    Circumscribe,
    Create,
    Flash,
    Group,
    GrowFromCenter,
    GrowFromEdge,
    Indicate,
    LaggedStart,
    Rectangle,
    Rotate,
    RoundedRectangle,
    ShowPassingFlash,
    UpdateFromAlphaFunc,
    VGroup,
    Wiggle,
)
from manim.utils.rate_functions import ease_out_cubic, smooth

from chapters._helpers import (
    CH01_IRAQ_GAUGE_LABEL,
    ChapterPlateEngine,
    ar_title,
    ch01_build_four_goals_colonnade,
    ch01_cost_vs_service_visual,
    ch01_decree_vs_law_diagram,
    ch01_institutional_charter_3d,
    ch01_ministry_emblem,
    ch01_revenue_transition_chart,
    ch01_s06_institutional_bridge,
    chapter_plate,
    cue_word_timestamps,
    framed_portrait_clean,
    lock_2d_hud,
    rtl_grid,
    rtl_row,
    rtl_stack,
)
from components import ShotScene
from components.arabic import pop_in
from components.badges import build_inline_metric_unit
from components.cards import editorial_list, layout_portrait_shot
from components.charts import animate_speedometer_gauge, rtl_bar_track, speedometer_gauge
from components.layout import divider, reveal_text, scaled_ar_label
from components.shot_helpers import (
    attach_fg_float,
    attach_fg_flow_packets,
    attach_fg_pulse,
    cine,
    kb_wait,
)
from components.tokens import C, SAFE_CONTENT_WIDTH, SIZE, ui_color as _ui_color
from pipeline.common import CORAL, GOLD, GREEN, SKY, TEAL, ensure_logo, store_shot

_plate = partial(chapter_plate, engine=None)
_ROOT_PLATES = ChapterPlateEngine("", cache_subdir="graded", center_mode=False)


class S01Hook(ShotScene):
    """0–20s opening hook: boxless institutional centerpiece featuring the official
    Ministry of Digital Economy emblem on RIGHT paired with RTL editorial typography
    and animated digital progress bar on LEFT over Baghdad's Tigris skyline."""

    PRIMARY_PLATE = "baghdad_clean.jpg"

    def build(self):
        plate = _plate(S01Hook.PRIMARY_PLATE, darken=0.36, tint=0.30)
        grid = rtl_grid()
        emblem = ch01_ministry_emblem(height=4.45)

        col_w = 6.55
        main_title = scaled_ar_label("وزارة الاقتصاد الرقمي", size=SIZE.main_title, color=C.CREAM, max_width=col_w, weight=BOLD)
        title_rule = divider(color=GOLD, width=float(main_title.width), stroke_width=2.8, opacity=0.90)
        subtitle = scaled_ar_label("خطوة نحو دولة رقمية حديثة", size=30, color=C.GOLD_LIGHT, max_width=col_w, weight=NORMAL)
        pillars = editorial_list(
            [(s, TEAL) for s in (
                "خدمات حكومية أسرع للمواطن",
                "ركائز متكاملة للاقتصاد الرقمي",
                "فرصة لمستقبل اقتصادي واعد",
            )],
            max_width=col_w, size=SIZE.body, item_buff=0.24, weight=NORMAL,
        )
        pb_half_w = (float(main_title.width) - 0.32) / 2.0
        pb_r_lbl = scaled_ar_label("الخدمات الرقمية", size=24, color=C.TEAL_LIGHT, max_width=pb_half_w, weight=NORMAL)
        pb_r_track = RoundedRectangle(width=pb_half_w, height=0.14, corner_radius=0.07, fill_color=C.SURFACE_ELEVATED, fill_opacity=0.82, stroke_color=TEAL, stroke_width=1.5)
        pb_r_fill = RoundedRectangle(width=pb_half_w * 0.82, height=0.10, corner_radius=0.05, fill_color=TEAL, fill_opacity=0.94, stroke_width=0).align_to(pb_r_track, LEFT)
        pb_r_grp = rtl_stack(pb_r_lbl, VGroup(pb_r_track, pb_r_fill), buff=0.10, aligned_edge=RIGHT)
        pb_fulcrum = divider(color=GOLD, width=0.06, height=0.34, orientation="v", style="bar", opacity=1.0)
        pb_l_lbl = scaled_ar_label("العائد الاقتصادي", size=24, color=C.GOLD_LIGHT, max_width=pb_half_w, weight=NORMAL)
        pb_l_track = RoundedRectangle(width=pb_half_w, height=0.14, corner_radius=0.07, fill_color=C.SURFACE_ELEVATED, fill_opacity=0.82, stroke_color=GREEN, stroke_width=1.5)
        pb_l_fill = RoundedRectangle(width=pb_half_w * 0.78, height=0.10, corner_radius=0.05, fill_color=GREEN, fill_opacity=0.94, stroke_width=0).align_to(pb_l_track, RIGHT)
        pb_l_grp = rtl_stack(pb_l_lbl, VGroup(pb_l_track, pb_l_fill), buff=0.10, aligned_edge=RIGHT)
        progress_bar = VGroup(pb_l_grp, pb_fulcrum, pb_r_grp).arrange(RIGHT, buff=0.10, aligned_edge=DOWN)
        progress_bar.right_fill, progress_bar.left_fill, progress_bar.fulcrum = pb_r_fill, pb_l_fill, pb_fulcrum

        title_rule.next_to(main_title, DOWN, buff=0.22, aligned_edge=RIGHT)
        subtitle.next_to(title_rule, DOWN, buff=0.30, aligned_edge=RIGHT)
        pillars.next_to(subtitle, DOWN, buff=0.32, aligned_edge=RIGHT)
        progress_bar.next_to(pillars, DOWN, buff=0.36, aligned_edge=RIGHT)

        left_col = Group(main_title, title_rule, subtitle, pillars, progress_bar)
        split = grid.speaker_split(emblem, left_col, portrait_side="RIGHT", buff=0.46, header_mob=None, gap=0.0, aligned_edge=None)
        return plate, main_title, (emblem, title_rule, subtitle, pillars, progress_bar, split)

    def construct(self):
        plate, main_title, (emblem, title_rule, subtitle, pillars, progress_bar, _split) = self.build()
        chunks = [emblem, main_title, title_rule, subtitle, pillars, progress_bar]

        def _animate(scene, _placed_head):
            if hasattr(scene, "cue_sound"):
                scene.cue_sound("hero_pop", label="S01Hook.frame1_impact", at=0.0)
            scene.add(plate)
            ensure_logo(scene)
            lock_2d_hud(scene, plate)
            cue_times = getattr(scene, "cue_times", {})
            frame1_rt = scene.dur("s01.plate", cap=0.50) if "s01.plate" in cue_times else 0.50
            hdr_rt = max(0.35, min(0.75, frame1_rt))
            reveal_text(scene, main_title, run_time=hdr_rt, plate_mob=plate, word_timestamps=cue_word_timestamps(scene, main_title, "s01.plate", hdr_rt))
            scene.play(pop_in(emblem, shift=UP * 0.16), Create(title_rule), pop_in(subtitle, shift=UP * 0.12), plate.animate.scale(1.03), run_time=frame1_rt, rate_func=ease_out_cubic)

            rows = list(pillars.rows)
            for idx, (row_mob, cue_key) in enumerate(zip(rows, ("s01.iraq_pass", "s01.cloud", "s01.google_cloud"))):
                if cue_key in cue_times:
                    kb_wait(scene, plate, cue_key)
                    row_rt = scene.dur(cue_key, cap=0.65)
                else:
                    row_rt = 0.55
                anims = [pop_in(row_mob, shift=LEFT * 0.22)]
                if idx == len(rows) - 1:
                    anims.extend([GrowFromEdge(progress_bar.right_fill, LEFT), GrowFromEdge(progress_bar.left_fill, RIGHT), GrowFromCenter(progress_bar.fulcrum)])
                scene.play(*anims, plate.animate.scale(1.008), run_time=max(0.35, row_rt), rate_func=ease_out_cubic)

            if "s01.loop" in cue_times:
                kb_wait(scene, plate, "s01.loop")
                loop_rt = scene.dur("s01.loop", cap=0.90)
            else:
                loop_rt = 0.85
            if hasattr(scene, "cue_sound"):
                scene.cue_sound("hero_pop", label="S01Hook.digital_opportunity")
            scene.play(ShowPassingFlash(title_rule.copy().set_color(C.CREAM), time_width=0.45), Flash(progress_bar.fulcrum.get_center(), color=GOLD, line_length=0.22, num_lines=10), plate.animate.scale(1.02), run_time=loop_rt, rate_func=ease_out_cubic)
            scene.play(Indicate(subtitle, scale_factor=1.04, color=GOLD), Indicate(progress_bar.fulcrum, scale_factor=1.18, color=GOLD), run_time=0.55)
            lock_2d_hud(scene, *chunks)
            store_shot(scene, Group(plate, *chunks))

        cine(
            self, plate, None, chunks, mode="custom", animate_fn=_animate, end_cue="s01.out",
            fg_motion=[
                ("float", emblem, {"amp": 0.03, "freq": 1.4}),
                ("pulse", progress_bar, {"base_opacity": 0.88, "amp": 0.10, "freq": 2.0}),
            ],
        )


class S02NoLaw(ShotScene):
    """Legal foundation contrast: `590 قرار وزاري` and `76 قرار نيابي` with proportional
    animated bars, paired with concrete animated ministerial decree folio & missing statute."""

    PRIMARY_PLATE = "s02_nolaw_supreme_court.jpg"

    def build(self):
        plate = _plate(S02NoLaw.PRIMARY_PLATE, darken=0.20, tint=0.35)
        grid = rtl_grid()
        hdr = grid.header_zone("شنو سند الوزارة القانوني؟", accent=GOLD, title_size=54)

        bar_w = 7.75
        primary_metric, _v1, _u1 = build_inline_metric_unit(
            CABINET_DECISION_AR, "قرار وزاري",
            value_size=74, unit_size=44, value_color=GOLD, unit_color=C.CREAM,
            value_weight=BOLD, unit_weight=NORMAL, unit_max_width=5.80, buff=0.38, enforce_min_size=False,
        )
        bar_590_track = rtl_bar_track(bar_w, 0.14, corner_radius=0.06)
        bar_590_fill = RoundedRectangle(width=bar_w * 0.93, height=0.14, corner_radius=0.06, fill_color=GOLD, fill_opacity=0.95, stroke_width=0).align_to(bar_590_track, RIGHT)
        bar_590 = VGroup(bar_590_track, bar_590_fill)

        secondary_metric, _v2, _u2 = build_inline_metric_unit(
            "76", "قرار نيابي",
            value_size=48, unit_size=32, value_color=C.TEAL_LIGHT, unit_color=C.TEXT_SOFT,
            value_weight=BOLD, unit_weight=NORMAL, unit_max_width=5.80, buff=0.34, enforce_min_size=False,
        )
        bar_76_track = rtl_bar_track(bar_w, 0.12, corner_radius=0.05)
        bar_76_fill = RoundedRectangle(width=bar_w * 0.17, height=0.12, corner_radius=0.05, fill_color=SKY, fill_opacity=0.95, stroke_width=0).align_to(bar_76_track, RIGHT)
        bar_76 = VGroup(bar_76_track, bar_76_fill)

        rule = divider(color=GOLD, width=bar_w, stroke_width=2.0, opacity=0.85)
        gap_right = scaled_ar_label("بلا قانون خاص", size=30, color=C.GOLD_LIGHT, max_width=3.60, bg=C.BG, weight=NORMAL)
        v_sep = divider(color=C.BORDER, height=0.64, orientation="v", stroke_width=2.5, opacity=0.80)
        gap_left = scaled_ar_label("بلا كلفة معلنة", size=30, color=C.GOLD_LIGHT, max_width=3.60, bg=C.BG, weight=NORMAL)
        gaps_row = VGroup(gap_left, v_sep, gap_right).arrange(RIGHT, buff=0.28)

        metrics_col = rtl_stack(primary_metric, bar_590, secondary_metric, bar_76, rule, gaps_row, buff=0.22, aligned_edge=RIGHT)
        legal_diagram = ch01_decree_vs_law_diagram()
        split = grid.split(
            legal_diagram,
            metrics_col,
            buff=0.36,
            header_mob=hdr,
            gap=0.16,
            equalize_heights=False,
            enforce_hierarchy=False,
            align_y_target=legal_diagram,
        )
        return plate, hdr, (primary_metric, bar_590, bar_590_fill, secondary_metric, bar_76, bar_76_fill, rule, gaps_row, legal_diagram, split)

    def construct(self):
        plate, hdr, (primary_metric, bar_590, bar_590_fill, secondary_metric, bar_76, bar_76_fill, rule, gaps_row, legal_diagram, _split) = self.build()
        chunks = [hdr, primary_metric, bar_590, secondary_metric, bar_76, rule, gaps_row, legal_diagram]

        def _animate(scene, _placed_head):
            kb_wait(scene, plate, "s02.doc")
            hdr_rt = max(0.35, scene.dur("s02.doc", cap=0.75))
            reveal_text(scene, hdr, run_time=hdr_rt, plate_mob=plate, word_timestamps=cue_word_timestamps(scene, hdr, "s02.doc", hdr_rt))
            scene.play(LaggedStart(*[GrowFromEdge(s, UP) for s in legal_diagram.sheets], lag_ratio=0.14), plate.animate.scale(1.03), run_time=hdr_rt, rate_func=ease_out_cubic)
            scene.play(GrowFromCenter(legal_diagram.seal), Flash(legal_diagram.seal.get_center(), color=GOLD, line_length=0.20, num_lines=8), run_time=0.40)

            kb_wait(scene, plate, "s02.hero")
            scene.play(pop_in(primary_metric, shift=UP * 0.16), GrowFromEdge(bar_590_fill, RIGHT), Create(legal_diagram.scale_arm), run_time=scene.dur("s02.hero", cap=0.80), rate_func=ease_out_cubic)
            scene.play(pop_in(secondary_metric, shift=UP * 0.14), GrowFromEdge(bar_76_fill, RIGHT), Rotate(legal_diagram.scale_arm, angle=-0.22, rate_func=ease_out_cubic), ShowPassingFlash(bar_590_fill.copy().set_color(C.CREAM), time_width=0.40), run_time=0.60)

            kb_wait(scene, plate, "s02.out")
            scene.play(Create(rule), Create(legal_diagram.connector), Create(legal_diagram.law_slot), Create(legal_diagram.warning_x), pop_in(gaps_row, shift=UP * 0.14), run_time=min(0.75, max(0.55, scene.dur("s02.out"))), rate_func=ease_out_cubic)
            scene.play(Wiggle(legal_diagram.warning_x, scale_value=1.12, rotation_angle=0.08), Indicate(gaps_row, scale_factor=1.04, color=CORAL), plate.animate.scale(1.02), run_time=0.50)
            lock_2d_hud(scene, plate, *chunks)
            store_shot(scene, Group(plate, *chunks))

        cine(
            self, plate, None, chunks, mode="custom", begin_cue="s02.plate", animate_fn=_animate,
            fg_motion=[
                ("float", legal_diagram, {"amp": 0.03, "freq": 1.4}),
                ("pulse", bar_590, {"base_opacity": 0.88, "amp": 0.10, "freq": 2.0}),
            ],
        )


class S03ExpansionCost(ShotScene):
    """Administrative expansion & operational cost framing: full-width 52pt header
    via `layout_portrait_shot`, enlarged 2:3 portrait of MP Hayam Al-Yasiri on RIGHT,
    and compact RTL editorial copy + explicitly labeled cost-vs-return indicator on LEFT."""

    PRIMARY_PLATE = "s03_pocket_baghdad_tigris.jpg"

    def build(self):
        plate = _plate(S03ExpansionCost.PRIMARY_PLATE, darken=0.36, tint=0.28)
        grid = rtl_grid()
        portrait = framed_portrait_clean("هيام الياسري", width=3.45, height=5.18, border=CORAL, border_width=10, focus=(0.5, 0.20))

        full_hdr_w = grid.safe_x - grid.LOGO_CLEAR_LEFT_X
        main_title = scaled_ar_label("كلفة التأسيس والتوسع الإداري", size=SIZE.main_title, color=C.CREAM, max_width=full_hdr_w, weight=BOLD)
        col_w = 7.15
        speaker_name = scaled_ar_label("هيام الياسري", size=30, color=C.CREAM, max_width=col_w, weight=BOLD)
        speaker_role = scaled_ar_label("نائبة ووزيرة اتصالات سابقة", size=24, color=C.GOLD_LIGHT, max_width=col_w, weight=NORMAL)
        speaker_block = rtl_stack(speaker_name, speaker_role, buff=0.10, aligned_edge=RIGHT)
        points = editorial_list(
            [(s, CORAL) for s in (
                "تأسيس أقسام ومناصب إدارية جديدة",
                "أثر الرسوم المقترحة على كلفة التوصيل",
                "موازنة الكلفة التشغيلية مع العائد",
            )],
            max_width=col_w, size=SIZE.body, item_buff=0.20, weight=NORMAL,
        )
        raw_cost = ch01_cost_vs_service_visual(width=col_w)
        lbl_expand = scaled_ar_label("توسع إداري", size=24, color=C.GOLD_LIGHT, max_width=2.10, weight=NORMAL)
        lbl_balance = scaled_ar_label("كلفة مقابل عائد", size=24, color=C.TEAL_LIGHT, max_width=2.60, weight=NORMAL)
        lbl_expand.next_to(raw_cost.pillars, DOWN, buff=0.22)
        lbl_balance.next_to(raw_cost.meter_pivot, DOWN, buff=0.22)
        cost_visual = VGroup(raw_cost, lbl_expand, lbl_balance)
        cost_visual.pillars = raw_cost.pillars
        cost_visual.flow_rail = raw_cost.flow_rail
        cost_visual.chevrons = raw_cost.chevrons
        cost_visual.meter_cost_fill = raw_cost.meter_cost_fill
        cost_visual.meter_return_fill = raw_cost.meter_return_fill
        cost_visual.meter_pivot = raw_cost.meter_pivot

        secondary_block = rtl_stack(speaker_block, points, cost_visual, buff=0.30, aligned_edge=RIGHT)
        title_group, secondary_block = layout_portrait_shot(
            grid, portrait, main_title, secondary_block,
            accent=CORAL, portrait_gap=0.45, header_gap=0.22,
        )
        title_rule = title_group[1]
        return plate, main_title, (title_rule, speaker_name, speaker_role, points, cost_visual, portrait, title_group)

    def construct(self):
        plate, main_title, (title_rule, speaker_name, speaker_role, points, cost_visual, portrait, _title_group) = self.build()
        chunks = [portrait, main_title, title_rule, speaker_name, speaker_role, points, cost_visual]

        def _animate(scene, _placed_head):
            ensure_logo(scene)
            kb_wait(scene, plate, "s03.q")
            hdr_rt = max(0.35, scene.dur("s03.q", cap=0.90))
            reveal_text(scene, main_title, run_time=hdr_rt, plate_mob=plate, word_timestamps=cue_word_timestamps(scene, main_title, "s03.q", hdr_rt))
            scene.play(Create(title_rule), pop_in(portrait, shift=UP * 0.16), pop_in(speaker_name, shift=UP * 0.12), pop_in(speaker_role, shift=UP * 0.10), plate.animate.scale(1.04), run_time=scene.dur("s03.q", cap=1.0), rate_func=ease_out_cubic)
            kb_wait(scene, plate, "s03.lab")
            scene.play(LaggedStart(*[pop_in(r, shift=LEFT * 0.22) for r in points.rows], lag_ratio=0.18), LaggedStart(*[GrowFromEdge(p, DOWN) for p in cost_visual.pillars], lag_ratio=0.16), Create(cost_visual.flow_rail), GrowFromEdge(cost_visual.meter_cost_fill, RIGHT), GrowFromEdge(cost_visual.meter_return_fill, LEFT), GrowFromCenter(cost_visual.meter_pivot), pop_in(cost_visual[1], shift=UP * 0.08), pop_in(cost_visual[2], shift=UP * 0.08), run_time=scene.dur("s03.lab", cap=0.95), rate_func=ease_out_cubic)
            scene.play(LaggedStart(*[GrowFromCenter(c) for c in reversed(cost_visual.chevrons)], lag_ratio=0.12), ShowPassingFlash(cost_visual.flow_rail.copy().set_color(C.CREAM), time_width=0.45), Indicate(cost_visual.pillars[-1], scale_factor=1.12, color=CORAL), plate.animate.scale(1.02), run_time=0.65)
            scene.play(LaggedStart(*[Indicate(c, scale_factor=1.22, color=C.CREAM) for c in reversed(cost_visual.chevrons)], lag_ratio=0.12), Indicate(cost_visual.meter_pivot, scale_factor=1.18, color=GOLD), run_time=0.55)
            lock_2d_hud(scene, plate, *chunks)
            store_shot(scene, Group(plate, *chunks))

        def _s03_motion(scene):
            attach_fg_float(scene, cost_visual[0], amp=0.028, freq=1.4)
            attach_fg_pulse(scene, cost_visual.meter_pivot, base_opacity=0.86, amp=0.14, freq=2.2, scale_amp=0.05)
            attach_fg_pulse(scene, cost_visual.pillars[-1], base_opacity=0.88, amp=0.12, freq=1.9, phase=1.0)
            pkts = attach_fg_flow_packets(scene, cost_visual.flow_rail, color=GOLD, count=3, radius=0.048, speed=0.55)
            scene.add(pkts)
            return pkts

        cine(
            self, plate, None, chunks, mode="custom", begin_cue="s03.plate", end_cue="s03.out",
            animate_fn=_animate, hud_mobs=chunks, fg_motion=_s03_motion,
        )


class S04SecondAfterOil(ShotScene):
    """Minister's 'second after oil' revenue claim: full-width 52pt header via
    `layout_portrait_shot`, enlarged 2:3 portrait of Mohammed Al-Daraji on RIGHT,
    and compact RTL copy + labeled oil-to-digital transition chart on LEFT."""

    PRIMARY_PLATE = "s04_dollar_central_bank_baghdad.jpg"

    def build(self):
        plate = _plate(S04SecondAfterOil.PRIMARY_PLATE, darken=0.26, tint=0.32)
        grid = rtl_grid()
        portrait = framed_portrait_clean("محمد صاحب الدراجي", width=3.45, height=5.18, border=GOLD, border_width=10, focus=(0.5, 0.22))

        full_hdr_w = grid.safe_x - grid.LOGO_CLEAR_LEFT_X
        main_title = scaled_ar_label("هل تكون الثانية بعد النفط؟", size=SIZE.main_title, color=C.CREAM, max_width=full_hdr_w, weight=BOLD)
        col_w = 7.15
        speaker_name = scaled_ar_label("محمد صاحب الدراجي", size=30, color=C.CREAM, max_width=col_w, weight=BOLD)
        speaker_role = scaled_ar_label("وزير الاقتصاد الرقمي", size=24, color=C.GOLD_LIGHT, max_width=col_w, weight=NORMAL)
        speaker_block = rtl_stack(speaker_name, speaker_role, buff=0.10, aligned_edge=RIGHT)
        tests_list = editorial_list(
            [(s, GOLD) for s in (
                "مقارنة العائد المعلن بحجم الموازنة",
                "التحقق من السند القانوني للوزارة",
                "قياس الأثر الفعلي في خدمات المواطن",
            )],
            max_width=col_w, size=SIZE.body, item_buff=0.20, weight=NORMAL,
        )
        raw_chart = ch01_revenue_transition_chart(width=col_w)
        lbl_oil = scaled_ar_label("النفط", size=24, color=C.GOLD_LIGHT, max_width=1.40, weight=NORMAL)
        lbl_dig = scaled_ar_label("الاقتصاد الرقمي", size=24, color=C.TEAL_LIGHT, max_width=2.60, weight=NORMAL)
        lbl_oil.next_to(raw_chart.oil_pillar, DOWN, buff=0.22)
        lbl_dig.next_to(raw_chart.growth_bars, DOWN, buff=0.22)
        revenue_chart = VGroup(raw_chart, lbl_oil, lbl_dig)
        revenue_chart.oil_pillar = raw_chart.oil_pillar
        revenue_chart.flow_rail = raw_chart.flow_rail
        revenue_chart.chevrons = raw_chart.chevrons
        revenue_chart.growth_bars = raw_chart.growth_bars
        revenue_chart.trendline = raw_chart.trendline
        revenue_chart.trend_tip = raw_chart.trend_tip

        secondary_block = rtl_stack(speaker_block, tests_list, revenue_chart, buff=0.30, aligned_edge=RIGHT)
        title_group, secondary_block = layout_portrait_shot(
            grid, portrait, main_title, secondary_block,
            accent=GOLD, portrait_gap=0.45, header_gap=0.22,
        )
        title_rule = title_group[1]
        return plate, main_title, (title_rule, speaker_name, speaker_role, tests_list, revenue_chart, portrait, title_group)

    def construct(self):
        plate, main_title, (title_rule, speaker_name, speaker_role, tests_list, revenue_chart, portrait, _title_group) = self.build()
        chunks = [portrait, main_title, title_rule, speaker_name, speaker_role, tests_list, revenue_chart]

        def _animate(scene, _placed_head):
            ensure_logo(scene)
            kb_wait(scene, plate, "s04.hero")
            hdr_rt = max(0.35, scene.dur("s04.hero", cap=0.90))
            reveal_text(scene, main_title, run_time=hdr_rt, plate_mob=plate, word_timestamps=cue_word_timestamps(scene, main_title, "s04.hero", hdr_rt))
            scene.play(Create(title_rule), pop_in(portrait, shift=UP * 0.16), pop_in(speaker_name, shift=UP * 0.12), pop_in(speaker_role, shift=UP * 0.10), plate.animate.scale(1.04), run_time=scene.dur("s04.hero", cap=1.0), rate_func=ease_out_cubic)
            kb_wait(scene, plate, "s04.unit")
            scene.play(LaggedStart(*[pop_in(r, shift=LEFT * 0.22) for r in tests_list.rows], lag_ratio=0.18), GrowFromEdge(revenue_chart.oil_pillar, DOWN), Create(revenue_chart.flow_rail), LaggedStart(*[GrowFromEdge(b, DOWN) for b in revenue_chart.growth_bars], lag_ratio=0.14), pop_in(revenue_chart[1], shift=UP * 0.08), pop_in(revenue_chart[2], shift=UP * 0.08), run_time=scene.dur("s04.unit", cap=0.95), rate_func=ease_out_cubic)
            scene.play(Create(revenue_chart.trendline), LaggedStart(*[GrowFromCenter(c) for c in reversed(revenue_chart.chevrons)], lag_ratio=0.14), ShowPassingFlash(revenue_chart.flow_rail.copy().set_color(C.CREAM), time_width=0.45), plate.animate.scale(1.02), run_time=0.65, rate_func=ease_out_cubic)
            scene.play(LaggedStart(*[Indicate(r.marker, scale_factor=1.22, color=GOLD) for r in tests_list.rows], lag_ratio=0.14), Flash(revenue_chart.trend_tip.get_center(), color=GREEN, line_length=0.20, num_lines=8), ShowPassingFlash(revenue_chart.flow_rail.copy().set_color(TEAL), time_width=0.45), run_time=0.60)
            lock_2d_hud(scene, plate, *chunks)
            store_shot(scene, Group(plate, *chunks))

        def _s04_motion(scene):
            attach_fg_float(scene, revenue_chart[0], amp=0.028, freq=1.4)
            attach_fg_pulse(scene, revenue_chart.trend_tip, base_opacity=0.88, amp=0.12, freq=2.2, scale_amp=0.08)
            attach_fg_pulse(scene, revenue_chart.oil_pillar, base_opacity=0.88, amp=0.10, freq=1.8, phase=1.1)
            pkts = attach_fg_flow_packets(scene, revenue_chart.flow_rail, color=TEAL, count=3, radius=0.048, speed=0.55)
            scene.add(pkts)
            return pkts

        cine(
            self, plate, None, chunks, mode="custom", begin_cue="s04.plate", end_cue="s04.out",
            animate_fn=_animate, hud_mobs=chunks, fg_motion=_s04_motion,
        )


class S05Gtmi(ShotScene):
    """World Bank GTMI 2025 benchmark via full-frame animated speedometer gauges:
    Iraq hero gauge (46.42) explicitly labeled «العراق» on RIGHT, paired with
    Saudi Arabia (99.64) and Jordan (91.40) gauges on LEFT."""

    def build(self):
        plate = _ROOT_PLATES.plate(
            "s05_gtmi_datacenter_racks.jpg", darken=0.58, tint=0.45, blur=8,
            scrims=(("top", 0.90, 0.46), ("bottom", 0.90, 0.52)),
        )
        grid = rtl_grid()
        hdr = grid.header_zone("مؤشر النضج الرقمي: العراق وجيرانه", accent=GOLD, title_size=SIZE.main_title)
        body_gap = 0.22
        _x0, _x1, y0, y1 = grid.body_bounds(header_mob=hdr, gap=body_gap)
        body_h = y1 - y0

        iraq_gauge = speedometer_gauge(
            GTMI_IRAQ_SCORE, label=CH01_IRAQ_GAUGE_LABEL, max_value=100.0,
            value_text=f"{GTMI_IRAQ_SCORE:.2f}", is_percent=False, size="hero",
            radius=2.05, arc_span_deg=210.0, color=GOLD,
            value_size=74, value_weight=BOLD, label_size=SIZE.subhead, label_weight=NORMAL, label_buff=0.22,
        )
        neighbor_cfg = {
            "label": None, "max_value": 100.0, "is_percent": False, "size": "compact",
            "radius": 1.22, "arc_span_deg": 200.0, "value_size": 46, "value_weight": BOLD,
        }
        saudi_gauge = speedometer_gauge(GTMI_SAUDI_SCORE, value_text=GTMI_SAUDI_SCORE_AR, color=C.TEAL_LIGHT, **neighbor_cfg)
        jordan_gauge = speedometer_gauge(GTMI_JORDAN_SCORE, value_text=GTMI_JORDAN_SCORE_AR, color=C.TEXT_LAVENDER, **neighbor_cfg)

        peer_v_gap = max(0.32, (body_h - float(saudi_gauge.height) - float(jordan_gauge.height)) / 3.0)
        gauges_col = Group(saudi_gauge, jordan_gauge).arrange(DOWN, buff=peer_v_gap)
        saudi_lbl = scaled_ar_label("السعودية", size=38, color=C.CREAM, max_width=2.60, bg=C.BG, weight=BOLD)
        jordan_lbl = scaled_ar_label("الأردن", size=38, color=C.CREAM, max_width=2.60, bg=C.BG, weight=BOLD)
        saudi_lbl.next_to(saudi_gauge, RIGHT, buff=0.42)
        jordan_lbl.next_to(jordan_gauge, RIGHT, buff=0.42).match_x(saudi_lbl)

        left_col = Group(gauges_col, saudi_lbl, jordan_lbl)
        grid.place_in_body(iraq_gauge, header_mob=hdr, gap=body_gap, align="RIGHT", valign="CENTER")
        grid.place_in_body(left_col, header_mob=hdr, gap=body_gap, align="LEFT", valign="CENTER")
        return plate, hdr, (iraq_gauge, saudi_gauge, jordan_gauge, saudi_lbl, jordan_lbl)

    def construct(self):
        plate, hdr, (iraq_gauge, saudi_gauge, jordan_gauge, saudi_lbl, jordan_lbl) = self.build()
        chunks = [hdr, iraq_gauge, saudi_gauge, jordan_gauge, saudi_lbl, jordan_lbl]

        def _animate(scene, _placed_head):
            kb_wait(scene, plate, "s05.iraq.name")
            hdr_rt = min(0.85, max(0.65, scene.dur("s05.iraq.name")))
            reveal_text(scene, hdr, run_time=hdr_rt, plate_mob=plate, word_timestamps=cue_word_timestamps(scene, hdr, "s05.iraq.name", hdr_rt))
            scene.play(pop_in(iraq_gauge, shift=UP * 0.14), LaggedStart(*[Indicate(t, scale_factor=1.30, color=GOLD) for t in iraq_gauge.ticks], lag_ratio=0.06), plate.animate.scale(1.03), run_time=hdr_rt)
            kb_wait(scene, plate, "s05.iraq.value")
            scene.play(animate_speedometer_gauge(iraq_gauge, run_time=1.15), pop_in(saudi_gauge, shift=UP * 0.14), pop_in(saudi_lbl, shift=LEFT * 0.14), pop_in(jordan_gauge, shift=UP * 0.14), pop_in(jordan_lbl, shift=LEFT * 0.14), run_time=scene.dur("s05.iraq.value", cap=1.25))
            scene.play(animate_speedometer_gauge(saudi_gauge, run_time=0.90), animate_speedometer_gauge(jordan_gauge, run_time=0.90), Indicate(iraq_gauge.readout, scale_factor=1.10, color=C.GOLD_LIGHT), run_time=0.90)

            base_frac = iraq_gauge.target_fraction
            def _live_tremor(mob, alpha: float):
                mob.set_fraction(base_frac + 0.012 * math.sin(alpha * 2.0 * PI) * (1.0 - alpha))

            scene.play(UpdateFromAlphaFunc(iraq_gauge, _live_tremor), Indicate(saudi_gauge.readout, scale_factor=1.10, color=GREEN), Indicate(jordan_gauge.readout, scale_factor=1.10, color=SKY), Indicate(iraq_gauge.hub, scale_factor=1.12, color=GOLD), plate.animate.scale(1.02), run_time=0.70, rate_func=smooth)
            iraq_gauge.set_fraction(base_frac)
            lock_2d_hud(scene, plate, *chunks)
            store_shot(scene, Group(plate, *chunks))

        cine(
            self, plate, None, chunks, mode="custom", begin_cue="s05.plate", end_cue="s05.out",
            animate_fn=_animate, hud_mobs=chunks,
            fg_motion=[
                ("float", iraq_gauge, {"amp": 0.03, "freq": 1.4}),
                ("float", saudi_gauge, {"amp": 0.025, "freq": 1.4, "phase": 1.1}),
                ("float", jordan_gauge, {"amp": 0.025, "freq": 1.4, "phase": 2.2}),
            ],
        )


class S06Title(ShotScene):
    """Mesopotamia-to-Digital Bridge anchored to «وزارة الاقتصاد الرقمي»: preserves the
    authentic `cuneiform.jpg` / `cpu_processor.jpg` split background plate while adding
    a concrete 3D institutional bridge architecture and >= 3 sustained foreground motion
    layers filling the 80% safe area."""

    def build(self):
        # CRITICAL: preserve cuneiform.jpg + cpu_processor.jpg background plate untouched
        plate = _ROOT_PLATES.split_rel(
            "cuneiform.jpg", "cpu_processor.jpg",
            darken=0.42, tint=0.18, seam=0.50,
            rfocus=(0.50, 0.54), lfocus=(0.48, 0.52),
            rzoom=1.24, lzoom=1.04, rsat=1.08, lsat=1.25,
            scrims=(("top", 0.34, 0.18), ("bottom", 0.96, 0.48)),
        )
        grid = rtl_grid()

        arch = ch01_s06_institutional_bridge(safe_width=SAFE_CONTENT_WIDTH)
        eyebrow = scaled_ar_label("وزارة الاقتصاد الرقمي", size=32, color=C.GOLD_LIGHT, max_width=SAFE_CONTENT_WIDTH, weight=BOLD)
        horizon_rail = divider(color=GOLD, width=SAFE_CONTENT_WIDTH * 0.84, stroke_width=2.8, opacity=0.90)
        tagline = ar_title(
            "حيث بدأت الكتابة، تبدأ الدولة الرقمية",
            size=52, color=C.CREAM, max_width=SAFE_CONTENT_WIDTH,
            alignment="CENTER", max_lines=1, strict_single_line=True,
        )
        title_block = rtl_stack(eyebrow, horizon_rail, tagline, buff=0.20, aligned_edge=ORIGIN)
        title_block.next_to(arch, DOWN, buff=0.38).match_x(arch)

        composition = Group(arch, title_block)
        grid.place_in_body(composition, header_mob=None, align="CENTER", valign="CENTER")
        return plate, tagline, (arch, eyebrow, horizon_rail)

    def construct(self):
        plate, tagline, (arch, eyebrow, horizon_rail) = self.build()
        chunks = [arch, eyebrow, horizon_rail, tagline]

        def _animate(scene, _placed_head):
            kb_wait(scene, plate, "s06.clay")
            eb_rt = max(0.35, scene.dur("s06.clay", cap=0.90))
            reveal_text(scene, eyebrow, run_time=eb_rt, plate_mob=plate, word_timestamps=cue_word_timestamps(scene, eyebrow, "s06.clay", eb_rt))
            scene.play(
                pop_in(arch.right_wing, shift=UP * 0.22),
                pop_in(arch.pedestal, shift=UP * 0.16),
                pop_in(arch.emblem, shift=UP * 0.18),
                plate.animate.scale(1.02),
                run_time=min(0.65, eb_rt),
                rate_func=ease_out_cubic,
            )
            kb_wait(scene, plate, "s06.now")
            tag_rt = max(0.35, scene.dur("s06.now", cap=0.95))
            reveal_text(scene, tagline, run_time=tag_rt, plate_mob=plate, word_timestamps=cue_word_timestamps(scene, tagline, "s06.now", tag_rt))
            scene.play(
                pop_in(arch.left_wing, shift=UP * 0.22),
                Create(arch.bridge_rail),
                LaggedStart(*[GrowFromCenter(n) for n in arch.nodes], lag_ratio=0.14),
                pop_in(arch.chips, shift=UP * 0.10),
                Create(horizon_rail),
                plate.animate.scale(1.02),
                run_time=min(0.65, tag_rt),
                rate_func=ease_out_cubic,
            )
            scene.play(
                ShowPassingFlash(arch.bridge_rail.copy().set_color(C.CREAM), time_width=0.45),
                ShowPassingFlash(horizon_rail.copy().set_color(C.TEAL_LIGHT), time_width=0.50),
                Indicate(arch.emblem, scale_factor=1.05, color=GOLD),
                Indicate(tagline, scale_factor=1.03, color=C.GOLD_LIGHT),
                plate.animate.scale(1.02),
                run_time=0.65,
                rate_func=smooth,
            )
            lock_2d_hud(scene, plate, *chunks)
            store_shot(scene, Group(plate, *chunks))

        def _s06_motion(scene):
            attach_fg_float(scene, arch.emblem, amp=0.032, freq=1.35)
            attach_fg_float(scene, arch.right_wing, amp=0.024, freq=1.25, phase=0.8)
            attach_fg_float(scene, arch.left_wing, amp=0.024, freq=1.25, phase=1.8)
            attach_fg_pulse(scene, horizon_rail, base_opacity=0.78, amp=0.18, freq=1.8)
            attach_fg_pulse(scene, arch.chips, base_opacity=0.75, amp=0.20, freq=2.2)
            bridge_pkts = attach_fg_flow_packets(scene, arch.bridge_rail, color=GOLD, count=4, radius=0.055, speed=0.42)
            flow_pkts = attach_fg_flow_packets(scene, horizon_rail, color=C.TEAL_LIGHT, count=3, radius=0.045, speed=0.48)
            scene.add(bridge_pkts, flow_pkts)
            return VGroup(bridge_pkts, flow_pkts)

        cine(
            self, plate, None, chunks, mode="custom", begin_cue="s06.plate", end_cue="s06.out",
            animate_fn=_animate, hud_mobs=chunks, fg_motion=_s06_motion,
        )


class S07NameShrink(ShotScene):
    """Boxless side-by-side comparison pairing the 3D institutional charter on RIGHT
    with parliament-vote vs official-website mandate scope on LEFT."""

    def build(self):
        plate = _plate("ziggurat_first.jpg", darken=0.20, tint=0.36)
        grid = rtl_grid()
        hdr = grid.header_zone("ليش اختصروا اسم الوزارة؟", accent=CORAL, title_size=50)
        charter = ch01_institutional_charter_3d()

        col_w = 6.95
        parl_head = ar_title("تصويت البرلمان", size=44, color=C.TEAL_LIGHT, max_width=col_w, alignment="RIGHT", max_lines=1, strict_single_line=True, weight=BOLD)
        parl_rule = divider(color=TEAL, width=col_w, stroke_width=3.0, opacity=0.88)
        parl_l1 = scaled_ar_label("الاقتصاد الرقمي والحوكمة", size=28, color=C.CREAM, max_width=col_w, bg=C.BG, weight=NORMAL)
        parl_l2 = scaled_ar_label("والعلوم والتكنولوجيا", size=28, color=C.TEAL_LIGHT, max_width=col_w, bg=C.BG, weight=NORMAL)
        parl_block = rtl_stack(parl_head, parl_rule, parl_l1, parl_l2, buff=0.20, aligned_edge=RIGHT)
        parl_rail = Rectangle(width=0.085, height=float(parl_block.height), fill_color=_ui_color(TEAL, C.BG), fill_opacity=0.92, stroke_width=0)
        parl_col = rtl_row(parl_rail, parl_block, buff=0.22, aligned_edge=UP)

        site_head = ar_title("الموقع الرسمي", size=44, color=C.CREAM, max_width=col_w, alignment="RIGHT", max_lines=1, strict_single_line=True, weight=BOLD)
        site_rule = divider(color=CORAL, width=col_w, stroke_width=3.0, opacity=0.88)
        site_l1 = scaled_ar_label("وزارة الاقتصاد الرقمي", size=28, color=C.CREAM, max_width=col_w, bg=C.BG, weight=NORMAL)
        site_l2 = scaled_ar_label("حذف «العلوم والتكنولوجيا» من الاسم", size=28, color=C.GOLD_LIGHT, max_width=col_w, bg=C.BG, weight=NORMAL)
        site_block = rtl_stack(site_head, site_rule, site_l1, site_l2, buff=0.20, aligned_edge=RIGHT)
        site_rail = Rectangle(width=0.085, height=float(site_block.height), fill_color=_ui_color(CORAL, C.BG), fill_opacity=0.92, stroke_width=0)
        site_col = rtl_row(site_rail, site_block, buff=0.22, aligned_edge=UP)

        left_col = rtl_stack(parl_col, site_col, buff=0.46, aligned_edge=RIGHT)
        split_page = grid.split(charter, left_col, buff=0.52, header_mob=hdr, gap=0.22, equalize_heights=False, enforce_hierarchy=False, align_y_target=charter)
        return plate, hdr, (charter, parl_col, parl_rule, site_col, site_rule, site_l2, split_page)

    def construct(self):
        plate, hdr, (charter, parl_col, parl_rule, site_col, site_rule, site_l2, _split_page) = self.build()
        chunks = [hdr, charter, parl_col, site_col]
        hud_2d = [hdr, parl_col, site_col]

        def _animate(scene, _placed_head):
            kb_wait(scene, plate, "s07.keep")
            hdr_rt = max(0.35, scene.dur("s07.keep", cap=0.95))
            reveal_text(scene, hdr, run_time=hdr_rt, plate_mob=plate, word_timestamps=cue_word_timestamps(scene, hdr, "s07.keep", hdr_rt))
            scene.play(pop_in(charter, shift=UP * 0.16), pop_in(parl_col, shift=LEFT * 0.18), Create(parl_rule), run_time=scene.dur("s07.keep", cap=1.0), rate_func=ease_out_cubic)
            kb_wait(scene, plate, "s07.drop1")
            scene.play(pop_in(site_col, shift=LEFT * 0.18), Create(site_rule), LaggedStart(*[Indicate(m, scale_factor=1.12, color=CORAL) for m in charter.redacted_marks], lag_ratio=0.18), run_time=scene.dur("s07.drop1", cap=0.95), rate_func=ease_out_cubic)
            kb_wait(scene, plate, "s07.q")
            scene.play(LaggedStart(*[Wiggle(m, scale_value=1.14, rotation_angle=0.08) for m in charter.redacted_marks], lag_ratio=0.16), Circumscribe(site_l2, color=CORAL, fade_out=True), Indicate(charter.seal, scale_factor=1.14, color=GOLD), plate.animate.scale(1.04), run_time=scene.dur("s07.q", cap=0.85))
            lock_2d_hud(scene, plate, *hud_2d)
            store_shot(scene, Group(plate, *chunks))

        cine(
            self, plate, None, chunks, mode="custom", begin_cue="s07.plate", end_cue="s07.out",
            animate_fn=_animate, hud_mobs=hud_2d,
            fg_motion=[
                ("float", charter, {"amp": 0.04, "freq": 1.35}),
                ("pulse", charter.seal, {"base_opacity": 0.88, "amp": 0.12, "freq": 2.0}),
            ],
        )


class S08FourGoals(ShotScene):
    """Institutional 4-column RTL editorial layout for the Ministry's four strategic
    goals with 4 bespoke dark-glass visuals above a unified golden data bus."""

    def build(self):
        plate = _plate("ch08_10/archive_shelves.jpg", darken=0.22, tint=0.38)
        grid = rtl_grid()
        hdr = grid.header_zone("أهداف الوزارة الأربعة", accent=GOLD, title_size=54)
        colonnade = ch01_build_four_goals_colonnade(grid, hdr)
        return plate, hdr, colonnade

    def construct(self):
        plate, hdr, (cols, headers, visuals, v_dividers, bus_grp, bus_rail, synth_strip) = self.build()
        c1, c2, c3, c4 = cols
        chunks = [hdr, c1, c2, c3, c4, v_dividers, bus_grp, synth_strip]

        def _animate(scene, _placed_head):
            kb_wait(scene, plate, "s08.citizen")
            hdr_rt = max(0.35, scene.dur("s08.citizen", cap=0.95))
            reveal_text(scene, hdr, run_time=hdr_rt, plate_mob=plate, word_timestamps=cue_word_timestamps(scene, hdr, "s08.citizen", hdr_rt))
            scene.play(pop_in(headers[0], shift=LEFT * 0.16), pop_in(visuals[0], shift=UP * 0.18), pop_in(headers[1], shift=LEFT * 0.16), pop_in(visuals[1], shift=UP * 0.18), Create(v_dividers[0]), plate.animate.scale(1.03), run_time=scene.dur("s08.citizen", cap=1.0), rate_func=ease_out_cubic)
            kb_wait(scene, plate, "s08.path")
            scene.play(Create(v_dividers[1]), pop_in(headers[2], shift=LEFT * 0.16), pop_in(visuals[2], shift=UP * 0.18), Create(v_dividers[2]), pop_in(headers[3], shift=LEFT * 0.16), pop_in(visuals[3], shift=UP * 0.18), Create(bus_grp), pop_in(synth_strip, shift=UP * 0.12), run_time=scene.dur("s08.path", cap=1.1), rate_func=ease_out_cubic)
            kb_wait(scene, plate, "s08.door")
            scene.play(ShowPassingFlash(bus_rail.copy().set_color(C.CREAM), time_width=0.45), LaggedStart(*[Indicate(h.num, scale_factor=1.10, color=GOLD) for h in headers], lag_ratio=0.14), LaggedStart(*[Indicate(v.glow_target, scale_factor=1.08, color=C.GOLD_LIGHT) for v in visuals], lag_ratio=0.14), run_time=scene.dur("s08.door", cap=1.1))
            lock_2d_hud(scene, plate, *chunks)
            store_shot(scene, Group(plate, *chunks))

        def _s08_motion(scene):
            for idx, vis in enumerate(visuals):
                attach_fg_float(scene, vis, amp=0.022, freq=1.35, phase=idx * 0.8)
                attach_fg_pulse(scene, vis.glow_target, base_opacity=0.88, amp=0.12, freq=1.9, phase=idx * 0.7)
            pkts = attach_fg_flow_packets(scene, bus_rail, color=GOLD, count=4, radius=0.06, speed=0.42)
            scene.add(pkts)
            return pkts

        cine(
            self, plate, None, chunks, mode="custom", begin_cue="s08.plate", end_cue="s08.out",
            animate_fn=_animate, hud_mobs=chunks, fg_motion=_s08_motion,
        )


__all__ = [
    "S01Hook",
    "S02NoLaw",
    "S03ExpansionCost",
    "S04SecondAfterOil",
    "S05Gtmi",
    "S06Title",
    "S07NameShrink",
    "S08FourGoals",
    "cue_word_timestamps",
]
