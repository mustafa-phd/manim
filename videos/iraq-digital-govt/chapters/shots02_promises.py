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
    CH02_PLATES,
    bar_chart_rtl,
    ch02_build_merge_vs_silo_diagram,
    ch02_build_pos_terminal_visual,
    ch02_build_s12_total_1048,
    ch02_build_ur_portal_phone,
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
    editorial_context as _editorial_context,
)
from components.icons import load_icon, load_product_logo
from components.layout import (
    ar_single_label as _ch02_lbl,
    divider as _divider,
    scaled_ar_label,
)
from components.shot_helpers import (
    attach_fg_float,
    attach_fg_flow_packets,
    attach_fg_pulse,
)
from components.three_d import radial_gauge_3d
from components.tokens import C, EASE, ui_color
from pipeline.common import CORAL, GOLD, TEAL


# ------------------------------------------------------------------ S09


class S09IraqPass(ShotScene):
    """Goal 1: Tall animated IraqPass smartphone mockup on RIGHT (revealed within
    first 2.5s) paired with boxless RTL editorial context and «بلا موعد» callout on LEFT."""

    def construct(self):
        plate_mob = _ch02_plate(
            "s09_iraq_pass_microchip.jpg", darken=0.26, tint=0.22, focus=(0.50, 0.50),
        ).scale(1.65)
        grid = rtl_grid()
        hdr = grid.header_zone("عراق باس", accent=TEAL, title_size=54)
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
            size=28, text_col="#FFD6DE", underline=True, secondary=True,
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
        hdr = grid.header_zone("الوزارة ما تبدي من الصفر", accent=GOLD, title_size=48)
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
        hdr = grid.header_zone("ورقية على بوابة إلكترونية؟", accent=GOLD, title_size=48)
        chart = bar_chart_rtl(
            [("خدمات إلكترونية", 591, "591", C.TEAL_LIGHT), ("خدمات ورقية", 457, "457", "#FFD6DE")],
            max_value=1048.0, width=7.10, bar_height=0.12, depth=0.08, row_buff=0.36,
            label_size=26, label_weight=NORMAL, label_color=C.CREAM, value_weight=BOLD,
        )
        paper_gauge = gauge_rtl(
            43.6, "خدمات ورقية", max_value=100.0, value_text="43.6%", is_percent=True,
            radius=1.54, stroke_width=10.0, color="#FFD6DE",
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
        hdr = grid.header_zone("خدمات بوابة أور المعلنة", accent=GOLD, title_size=48)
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
        hdr = grid.header_zone("تطبيقان بنفس الاسم", accent=GOLD, title_size=48)

        # Preserve PR #506 2021 iraqpass_2021.svg logo on phone_2021 & uncircled Arabic ؟ on phone_2026
        health_emblem = load_product_logo("iraqpass_2021.svg", height=0.72)
        phone_2026 = smartphone_mockup(
            width=2.22, height=4.70, accent=TEAL, status_color=TEAL,
            title_text="عراق باس", title_size=28, badge_text="2026", emblem_text="؟",
            show_scan_arc=False, show_qr=False, show_chip=False, show_bars=True,
            bar_values=((0.88, TEAL), (0.64, C.CREAM), (0.76, TEAL)), badge_size=42,
        )
        phone_2021 = smartphone_mockup(
            width=2.22, height=4.70, accent=GOLD, status_color=GOLD,
            title_text="عراق باس", title_size=28, badge_text="2021", emblem_mob=health_emblem,
            show_scan_arc=False, show_qr=False, show_chip=False, show_bars=True,
            bar_values=((0.82, GOLD), (0.58, C.CREAM), (0.70, GOLD)), badge_size=42,
        )
        col_c = ui_color(CORAL, C.BG)
        hub = load_icon("exclamation-triangle-fill", pack="bootstrap", color=col_c, height=0.62)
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
        hdr = grid.header_zone("يوحّد بوابة أور… لو يكررها؟", accent=GOLD, title_size=48)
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
        hdr = grid.header_zone("صفر نقد؟", accent=GOLD, title_size=50)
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
        title_mob = _ch02_lbl("من يصدر الدينار الرقمي؟", max_width=6.80, color=C.TEXT, size=50, alignment="RIGHT")
        title_bar = _divider(color=gold_c, width=2.60, stroke_width=2.4, opacity=0.92)
        title_block = rtl_stack(title_mob, title_bar, buff=0.14, aligned_edge=RIGHT)

        speaker_name = scaled_ar_label("مظهر محمد صالح", max_width=info_w, color=C.CREAM, size=30, alignment="RIGHT", fit_via_scale=True, weight=BOLD)
        speaker_role = scaled_ar_label(MUDHER_SALIH_TITLE_AR, max_width=info_w, color=C.GOLD_LIGHT, size=24, alignment="RIGHT", fit_via_scale=True, weight=NORMAL)
        speaker_block = rtl_stack(speaker_name, speaker_role, buff=0.12, aligned_edge=RIGHT)

        cbi_bar = _divider(color=gold_c, width=2.25, stroke_width=2.4, opacity=0.94)
        cbi_t1 = scaled_ar_label("البنك المركزي", max_width=2.35, color=C.GOLD_LIGHT, size=26, alignment="RIGHT", fit_via_scale=True, weight=BOLD)
        cbi_t2 = scaled_ar_label("إصدار العملة", max_width=2.35, color=C.CREAM, size=24, alignment="RIGHT", fit_via_scale=True, weight=NORMAL)
        cbi_node = VGroup(cbi_bar, cbi_t1, cbi_t2).arrange(DOWN, buff=0.14)

        min_bar = _divider(color=teal_c, width=2.85, stroke_width=2.4, opacity=0.94)
        min_t1 = scaled_ar_label(CANONICAL_MINISTRY_NAME_AR, max_width=3.55, color=C.CREAM, size=26, alignment="RIGHT", fit_via_scale=True, weight=BOLD)
        min_t2 = scaled_ar_label("دعم تقني فقط", max_width=3.55, color=C.TEAL_LIGHT, size=24, alignment="RIGHT", fit_via_scale=True, weight=NORMAL)
        min_node = VGroup(min_bar, min_t1, min_t2).arrange(DOWN, buff=0.14)

        flow_row = rtl_row(cbi_node, min_node, buff=0.88, aligned_edge=UP)
        arrow_y = float(cbi_t1.get_center()[1])
        ledger_arrow = Arrow([float(cbi_node.get_left()[0]), arrow_y, 0.0], [float(min_node.get_right()[0]), arrow_y, 0.0], color=gold_c, buff=0.16, stroke_width=2.8, max_tip_length_to_length_ratio=0.28)
        flow_visual = VGroup(flow_row, ledger_arrow)

        takeaway_dot = Dot(radius=0.06, color=gold_c, fill_opacity=0.95)
        takeaway_lbl = scaled_ar_label("السياسة النقدية حصرية للبنك المركزي", max_width=info_w - 0.30, color=C.CREAM, size=24, alignment="RIGHT", fit_via_scale=True, weight=NORMAL)
        takeaway = rtl_row(takeaway_dot, takeaway_lbl, buff=0.16)

        secondary_block = rtl_stack(speaker_block, flow_visual, takeaway, buff=0.32, aligned_edge=RIGHT)
        left_col = rtl_stack(title_block, secondary_block, buff=0.58, aligned_edge=RIGHT)
        composition = rtl_row(portrait, left_col, buff=0.30)
        grid.place_in_body(composition, header_mob=None, strict=True)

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
        hdr = grid.header_zone(f"{CASH_OUTSIDE_BANKS_PERCENT}% من العملة خارج المصارف", accent=CORAL, title_size=48)
        gauge = radial_gauge_3d(
            CASH_OUTSIDE_BANKS_PERCENT / 100.0,
            outer_radius=1.74,
            inner_radius=1.58,
            depth=0.14,
            color="#FFD6DE",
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
            [("خارج المصارف", CASH_OUTSIDE_BANKS_PERCENT, f"{CASH_OUTSIDE_BANKS_PERCENT}%", "#FFD6DE"), ("داخل المصارف", 100 - CASH_OUTSIDE_BANKS_PERCENT, f"{100 - CASH_OUTSIDE_BANKS_PERCENT}%", C.TEAL_LIGHT)],
            max_value=100.0, width=6.95, bar_height=0.12, depth=0.08, row_buff=0.28,
            label_size=26, label_weight=NORMAL, label_color=C.CREAM, value_weight=BOLD, is_percent=True,
        )
        cash_icons = VGroup(
            *[load_icon("cash-stack", pack="bootstrap", color=ui_color(CORAL, C.BG), height=0.40) for _ in range(9)],
            load_icon("bank2", pack="bootstrap", color=ui_color(TEAL, C.BG), height=0.40),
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
