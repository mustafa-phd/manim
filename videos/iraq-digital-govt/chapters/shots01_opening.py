"""Chapter 1 (S01–S08) — Ground-up RTL Studio Rebuild (Wave 25C).

Every shot is composed from scratch on `RTLGrid` with strict right-aligned
Arabic typography (>= 38pt mobile floor), SMPTE title-safe bounds, top-left
logo clearance, bottom-15% mobile caption floor clearance (`y >= -2.55`),
translucent glass cards, uniform bordered portraits, and sleek RTL gauges over
verified subject-matched 4K photography.
"""
from __future__ import annotations

from functools import partial

from episode_facts import CABINET_DECISION_AR, GTMI_IRAQ_SCORE
from manim import RIGHT, UP, Group
from manim.utils.rate_functions import ease_out_cubic

from chapters._helpers import (
    ar_numbered_list,
    bar_chart_rtl,
    chapter_plate,
    cue_word_timestamps,
    equalize_card_heights,
    framed_portrait_clean,
    gauge_rtl,
    glass_card,
    icon_label_block,
    kpi_badge,
    kpi_row_rtl,
    lock_2d_hud,
    rtl_grid,
    rtl_stack,
)
from components import ShotScene
from components.arabic import pop_in
from components.cards import card_row
from components.shot_helpers import cine, kb_wait
from components.tokens import C
from pipeline.common import CORAL, GOLD, GREEN, SKY, TEAL, ensure_logo, store_shot

_plate = partial(chapter_plate, engine=None)


class S01Hook(ShotScene):
    """0–20s opening hook: citizen transactions & money at stake, 3 headline
    promises (عراق باس / الحوسبة السحابية / كوكل كلاود), and Zeigarnik open loop."""

    REPLACED_LEGACY_PLATE = "oil.jpg"
    PRIMARY_PLATE = "ch02_04/scene_s09.jpg"

    def build(self):
        plate = _plate(S01Hook.PRIMARY_PLATE, darken=0.38, tint=0.26)
        grid = rtl_grid()
        hdr = grid.header_zone(
            "معاملتك وفلوسك على المحك",
            accent=GOLD,
            title_size=44,
        )

        c_pass = glass_card(
            "عراق باس",
            body="تطبيق موحد",
            accent=TEAL,
            icon_name="phone-fill",
            width=5.40,
            min_height=1.00,
            height_budget=1.40,
            title_size=38,
            body_size=38,
        )
        c_cloud = glass_card(
            "السحابة",
            body="سحابة وطنية",
            accent=SKY,
            icon_name="cloud-fill",
            width=5.40,
            min_height=1.00,
            height_budget=1.40,
            title_size=38,
            body_size=38,
        )
        c_google = glass_card(
            "كوكل كلاود",
            body="اتفاقيات سحابية",
            accent=GOLD,
            icon_name="hdd-stack-fill",
            width=11.00,
            min_height=0.95,
            height_budget=1.30,
            title_size=38,
            body_size=38,
        )
        top_promises = card_row([c_pass, c_cloud], buff=0.22)

        loop_card = icon_label_block(
            "الحكم: منو يدفع… ومنو يستفيد؟",
            accent=GOLD,
            icon_name="bank",
            max_width=10.8,
            title_size=38,
        )

        body = rtl_stack(top_promises, c_google, loop_card, buff=0.10, aligned_edge=RIGHT)
        grid.place_in_body(body, header_mob=hdr, gap=0.12, align="CENTER", valign="CENTER")
        return plate, hdr, (c_pass, c_cloud, c_google, loop_card)

    def construct(self):
        plate, hdr, (c_pass, c_cloud, c_google, loop_card) = self.build()
        chunks = [hdr, c_pass, c_cloud, c_google, loop_card]

        def _animate(scene, _placed_head):
            if hasattr(scene, "cue_sound"):
                scene.cue_sound("hero_pop", label="S01Hook.frame1_impact", at=0.0)
            scene.add(plate)
            ensure_logo(scene)
            lock_2d_hud(scene, plate)

            cue_times = getattr(scene, "cue_times", {})
            frame1_rt = scene.dur("s01.plate", cap=0.38) if "s01.plate" in cue_times else 0.38
            scene.play(
                pop_in(hdr, shift=UP * 0.14),
                pop_in(c_pass, shift=UP * 0.14),
                pop_in(c_cloud, shift=UP * 0.14),
                plate.animate.scale(1.03),
                run_time=frame1_rt,
                rate_func=ease_out_cubic,
            )
            lock_2d_hud(scene, hdr, c_pass, c_cloud)

            if "s01.google_cloud" in cue_times:
                kb_wait(scene, plate, "s01.google_cloud")
                rt = scene.dur("s01.google_cloud", cap=0.45)
            else:
                rt = 0.45
            scene.play(pop_in(c_google, shift=UP * 0.14), run_time=rt, rate_func=ease_out_cubic)
            lock_2d_hud(scene, c_google)

            if "s01.loop" in cue_times:
                kb_wait(scene, plate, "s01.loop")
                loop_rt = scene.dur("s01.loop", cap=0.80)
            else:
                loop_rt = 0.70
            if hasattr(scene, "cue_sound"):
                scene.cue_sound("alert", label="S01Hook.zeigarnik_open_loop")
            scene.play(
                pop_in(loop_card, shift=UP * 0.16),
                run_time=loop_rt,
                rate_func=ease_out_cubic,
            )
            lock_2d_hud(scene, loop_card)
            store_shot(scene, Group(plate, *chunks))

        cine(self, plate, None, chunks, mode="custom", animate_fn=_animate, end_cue="s01.out")


class S02NoLaw(ShotScene):
    """Legal foundation contrast: Cabinet Decision 590 + Parliamentary Decision 76
    vs absence of a published enabling statute and cost disclosure."""

    REPLACED_LEGACY_PLATE = "paper.jpg"
    PRIMARY_PLATE = "ch11_14/s113_draft_three_month_deadline.jpg"

    def build(self):
        plate = _plate(S02NoLaw.PRIMARY_PLATE, darken=0.40, tint=0.28)
        grid = rtl_grid()
        hdr = grid.header_zone(
            "شنو سند الوزارة القانوني؟",
            accent=GOLD,
            title_size=44,
        )

        decree_kpi = kpi_badge(
            CABINET_DECISION_AR,
            "قرار وزاري",
            sublabel="وقرار نيابي 76",
            accent=GOLD,
            icon_name="bank2",
            value_size=60,
            label_size=38,
            width=5.25,
        )
        gaps_card = glass_card(
            "بلا قانون خاص",
            bullets=[
                "بلا صلاحيات محددة",
                "بلا كلفة معلنة",
            ],
            accent=CORAL,
            icon_name="shield-fill-x",
            width=5.35,
            min_height=2.0,
            height_budget=2.9,
            title_size=38,
            body_size=38,
            accent_bar="right",
        )
        split = card_row([decree_kpi, gaps_card], buff=0.20)
        grid.place_in_body(split, header_mob=hdr, gap=0.16)
        return plate, hdr, (decree_kpi, gaps_card, split)

    def construct(self):
        plate, hdr, (decree_kpi, gaps_card, _split) = self.build()
        chunks = [hdr, decree_kpi, gaps_card]

        def _animate(scene, _placed_head):
            kb_wait(scene, plate, "s02.doc")
            scene.play(pop_in(hdr, shift=UP * 0.14), run_time=scene.dur("s02.doc", cap=0.75))
            kb_wait(scene, plate, "s02.hero")
            scene.play(
                pop_in(decree_kpi, shift=UP * 0.16),
                run_time=scene.dur("s02.hero", cap=1.1),
                rate_func=ease_out_cubic,
            )
            kb_wait(scene, plate, "s02.out")
            scene.play(
                pop_in(gaps_card, shift=UP * 0.14),
                run_time=min(0.60, scene.dur("s02.out")),
            )
            lock_2d_hud(scene, plate, *chunks)
            store_shot(scene, Group(plate, *chunks))

        cine(self, plate, None, chunks, mode="custom", begin_cue="s02.plate", animate_fn=_animate)


class S03Pocket(ShotScene):
    """Pocket impact & administrative expansion warning with uniform bordered
    portrait of MP Hayam Al-Yasiri."""

    def build(self):
        plate = _plate("ch02_04/delivery_boxes.jpg", darken=0.38, tint=0.28)
        grid = rtl_grid()
        hdr = grid.header_zone(
            "بأي ثمن على جيبك؟",
            accent=CORAL,
            title_size=44,
        )

        stakes_card = glass_card(
            "هيام الياسري",
            bullets=[
                "وزيرة اتصالات سابقة",
                "رسوم ترفع التوصيل",
                "مناصب ومخصصات جديدة",
            ],
            accent=CORAL,
            icon_name="truck",
            width=7.60,
            min_height=2.5,
            height_budget=3.6,
            title_size=38,
            body_size=38,
        )
        portrait = framed_portrait_clean(
            "هيام الياسري",
            width=2.64,
            height=3.96,
            border=CORAL,
            border_width=10,
            focus=(0.5, 0.20),
        )
        split = grid.split(stakes_card, portrait, buff=0.38, header_mob=hdr, gap=0.14)
        return plate, hdr, (stakes_card, portrait, split)

    def construct(self):
        plate, hdr, (stakes_card, portrait, _split) = self.build()
        chunks = [hdr, stakes_card, portrait]

        def _animate(scene, _placed_head):
            ensure_logo(scene)
            kb_wait(scene, plate, "s03.q")
            scene.play(
                pop_in(hdr, shift=UP * 0.14),
                pop_in(stakes_card, shift=UP * 0.16),
                plate.animate.scale(1.04),
                run_time=scene.dur("s03.q", cap=1.1),
                rate_func=ease_out_cubic,
            )
            kb_wait(scene, plate, "s03.lab")
            scene.play(
                pop_in(portrait, shift=UP * 0.16),
                run_time=scene.dur("s03.lab", cap=0.80),
            )
            lock_2d_hud(scene, plate, *chunks)
            store_shot(scene, Group(plate, *chunks))

        cine(
            self,
            plate,
            None,
            chunks,
            mode="custom",
            begin_cue="s03.plate",
            end_cue="s03.out",
            animate_fn=_animate,
            hud_mobs=chunks,
        )


class S04Dollar(ShotScene):
    """Minister's 'second after oil' pledge framed by the episode's 3-test
    evaluation framework and uniform bordered portrait of Minister Al-Darraji."""

    def build(self):
        plate = _plate("iraqi_dinar_bundles_crop.jpg", darken=0.34, tint=0.26)
        grid = rtl_grid()
        hdr = grid.header_zone(
            "الثانية بعد النفط؟",
            accent=GOLD,
            title_size=46,
        )

        speaker_note = icon_label_block(
            "الوزير محمد الدراجي",
            accent=GOLD,
            icon_name="person-badge-fill",
            max_width=6.8,
            title_size=38,
        )
        tests_list = ar_numbered_list(
            [
                "الحساب: هل تكفي الأرقام؟",
                "القانون على الأرض",
                "معاملة تخلص من الموبايل",
            ],
            size=38,
            color=C.CREAM,
            num_color=GOLD,
            max_width=6.8,
            item_buff=0.16,
        )
        right_col = rtl_stack(speaker_note, tests_list, buff=0.16, aligned_edge=RIGHT)
        portrait = framed_portrait_clean(
            "محمد صاحب الدراجي",
            width=2.64,
            height=3.96,
            border=GOLD,
            border_width=10,
            focus=(0.5, 0.22),
        )
        split = grid.split(right_col, portrait, buff=0.48, header_mob=hdr, gap=0.14)
        return plate, hdr, (right_col, portrait, split)

    def construct(self):
        plate, hdr, (tests_list, portrait, _split) = self.build()
        chunks = [hdr, tests_list, portrait]

        def _animate(scene, _placed_head):
            kb_wait(scene, plate, "s04.hero")
            scene.play(
                pop_in(hdr, shift=UP * 0.14),
                pop_in(portrait, shift=UP * 0.16),
                plate.animate.scale(1.04),
                run_time=scene.dur("s04.hero", cap=1.0),
                rate_func=ease_out_cubic,
            )
            kb_wait(scene, plate, "s04.unit")
            scene.play(
                pop_in(tests_list, shift=UP * 0.16),
                run_time=scene.dur("s04.unit", cap=0.85),
            )
            lock_2d_hud(scene, plate, *chunks)
            store_shot(scene, Group(plate, *chunks))

        cine(
            self,
            plate,
            None,
            chunks,
            mode="custom",
            begin_cue="s04.plate",
            end_cue="s04.out",
            animate_fn=_animate,
            hud_mobs=chunks,
        )


class S05Gtmi(ShotScene):
    """World Bank GTMI 2025 benchmark: Iraq (46.42/100) vs Saudi Arabia (99.64)
    and Jordan (91.40) via honest 0-100 RTL bars paired with Iraq radial gauge."""

    def build(self):
        plate = _plate("ch11_14/datacenter.jpg", darken=0.40, tint=0.28)
        grid = rtl_grid()
        hdr = grid.header_zone(
            "مؤشر النضج الرقمي: العراق وجيرانه",
            accent=GOLD,
            title_size=42,
        )

        bars = bar_chart_rtl(
            [
                ("السعودية", 99.64, "99.6", GREEN),
                ("الأردن", 91.40, "91.4", SKY),
                ("العراق", GTMI_IRAQ_SCORE, f"{GTMI_IRAQ_SCORE:.1f}", GOLD),
            ],
            max_value=100.0,
            width=7.10,
            bar_height=0.26,
            row_buff=0.30,
            label_size=38,
        )

        gauge = gauge_rtl(
            GTMI_IRAQ_SCORE,
            "درجة العراق",
            max_value=100.0,
            value_text=f"{GTMI_IRAQ_SCORE:.1f}",
            is_percent=False,
            radius=1.28,
            stroke_width=18.0,
            color=GOLD,
            value_size=44,
            label_size=38,
        )
        gauge.ring.lint_ignore = True
        split = grid.split(bars, gauge, buff=0.38, header_mob=hdr, gap=0.16)
        return plate, hdr, (bars, gauge, split)

    def construct(self):
        plate, hdr, (bars, gauge, _split) = self.build()
        chunks = [hdr, bars, gauge]

        def _animate(scene, _placed_head):
            kb_wait(scene, plate, "s05.iraq.name")
            scene.play(
                pop_in(hdr, shift=UP * 0.14),
                pop_in(bars, shift=UP * 0.14),
                run_time=min(0.70, scene.dur("s05.iraq.name")),
            )
            kb_wait(scene, plate, "s05.iraq.value")
            scene.play(
                pop_in(gauge, shift=UP * 0.16),
                run_time=scene.dur("s05.iraq.value", cap=1.2),
                rate_func=ease_out_cubic,
            )
            lock_2d_hud(scene, plate, *chunks)
            store_shot(scene, Group(plate, *chunks))

        cine(
            self,
            plate,
            None,
            chunks,
            mode="custom",
            begin_cue="s05.plate",
            end_cue="s05.out",
            animate_fn=_animate,
            hud_mobs=chunks,
        )


class S06Title(ShotScene):
    """Clay tablet to digital state identity quote comparison over authentic
    cuneiform tablet photography."""

    def build(self):
        plate = _plate("cuneiform.jpg", darken=0.38, tint=0.24)
        grid = rtl_grid()
        hdr = grid.header_zone(
            "«حيث بدأت الكتابة»",
            accent=GOLD,
            title_size=44,
        )

        r_col = glass_card(
            "ألواح الطين",
            bullets=[
                "بداية الكتابة",
                "عبارة بلا مصدر",
            ],
            accent=GOLD,
            icon_name="journal-text",
            width=5.45,
            min_height=2.0,
            height_budget=2.8,
            title_size=38,
            body_size=38,
            accent_bar="right",
            content_align="top",
        )
        l_col = glass_card(
            "الدولة الرقمية",
            bullets=[
                "الحكم بالأداء",
                "المواطن بعده بورق",
            ],
            accent=TEAL,
            icon_name="cpu-fill",
            width=5.45,
            min_height=2.0,
            height_budget=2.8,
            title_size=38,
            body_size=38,
            accent_bar="right",
            content_align="top",
        )
        cols = card_row([r_col, l_col], buff=0.20)
        grid.place_in_body(cols, header_mob=hdr, gap=0.14)
        return plate, hdr, (r_col, l_col, cols)

    def construct(self):
        plate, hdr, (r_col, l_col, _cols) = self.build()
        chunks = [hdr, r_col, l_col]

        def _animate(scene, _placed_head):
            kb_wait(scene, plate, "s06.clay")
            scene.play(
                pop_in(hdr, shift=UP * 0.14),
                pop_in(r_col, shift=UP * 0.16),
                plate.animate.scale(1.04),
                run_time=scene.dur("s06.clay", cap=1.0),
            )
            kb_wait(scene, plate, "s06.now")
            scene.play(
                pop_in(l_col, shift=UP * 0.16),
                run_time=scene.dur("s06.now", cap=0.9),
            )
            lock_2d_hud(scene, plate, *chunks)
            store_shot(scene, Group(plate, *chunks))

        cine(
            self,
            plate,
            None,
            chunks,
            mode="custom",
            begin_cue="s06.plate",
            end_cue="s06.out",
            animate_fn=_animate,
            hud_mobs=chunks,
        )


class S07NameShrink(ShotScene):
    """Parliamentary vote name (including Science & Technology) vs shortened
    official website title over Ur Ziggurat plate."""

    def build(self):
        plate = _plate("ziggurat_first.jpg", darken=0.38, tint=0.28)
        grid = rtl_grid()
        hdr = grid.header_zone(
            "ليش اختصروا اسم الوزارة؟",
            accent=CORAL,
            title_size=44,
        )

        r_col = glass_card(
            "اسم البرلمان",
            bullets=[
                "اقتصاد وحوكمة",
                "علوم وتكنولوجيا",
            ],
            accent=TEAL,
            icon_name="bank2",
            width=5.45,
            min_height=2.0,
            height_budget=2.8,
            title_size=38,
            body_size=38,
            accent_bar="right",
            content_align="top",
        )
        l_col = glass_card(
            "اسم الموقع",
            bullets=[
                "اقتصاد وحوكمة",
                "حذف «العلوم»",
            ],
            accent=CORAL,
            icon_name="exclamation-triangle-fill",
            width=5.45,
            min_height=2.0,
            height_budget=2.8,
            title_size=38,
            body_size=38,
            accent_bar="right",
            content_align="top",
        )
        cols = card_row([r_col, l_col], buff=0.20)
        grid.place_in_body(cols, header_mob=hdr, gap=0.14)
        return plate, hdr, (r_col, l_col, cols)

    def construct(self):
        plate, hdr, (r_col, l_col, _cols) = self.build()
        chunks = [hdr, r_col, l_col]

        def _animate(scene, _placed_head):
            kb_wait(scene, plate, "s07.keep")
            scene.play(
                pop_in(hdr, shift=UP * 0.14),
                pop_in(r_col, shift=UP * 0.16),
                run_time=scene.dur("s07.keep", cap=1.0),
            )
            kb_wait(scene, plate, "s07.drop1")
            scene.play(
                pop_in(l_col, shift=UP * 0.16),
                run_time=scene.dur("s07.drop1", cap=0.9),
                rate_func=ease_out_cubic,
            )
            kb_wait(scene, plate, "s07.q")
            scene.play(
                plate.animate.scale(1.04),
                run_time=scene.dur("s07.q", cap=0.8),
            )
            lock_2d_hud(scene, plate, *chunks)
            store_shot(scene, Group(plate, *chunks))

        cine(
            self,
            plate,
            None,
            chunks,
            mode="custom",
            begin_cue="s07.plate",
            end_cue="s07.out",
            animate_fn=_animate,
            hud_mobs=chunks,
        )


class S08PaperMaze(ShotScene):
    """Citizen paper maze transitioning to the 4 scattered ministry goals
    mapped from ministerial statements."""

    def build(self):
        plate = _plate("ch08_10/archive_shelves.jpg", darken=0.40, tint=0.32)
        grid = rtl_grid()
        hdr = grid.header_zone(
            "أهداف الوزارة الأربعة",
            accent=GOLD,
            title_size=44,
        )

        g1 = glass_card(
            "1. عراق باس",
            body="تطبيق موحد",
            accent=TEAL,
            icon_name="phone-fill",
            width=5.35,
            min_height=1.20,
            height_budget=1.80,
            title_size=38,
            body_size=38,
            accent_bar="right",
        )
        g2 = glass_card(
            "2. صفر نقد",
            body="تقليل الكاش",
            accent=GOLD,
            icon_name="wallet-fill",
            width=5.35,
            min_height=1.20,
            height_budget=1.80,
            title_size=38,
            body_size=38,
            accent_bar="right",
        )
        g3 = glass_card(
            "3. السحابة",
            body="توطين البيانات",
            accent=SKY,
            icon_name="cloud-fill",
            width=5.35,
            min_height=1.20,
            height_budget=1.80,
            title_size=38,
            body_size=38,
            accent_bar="right",
        )
        g4 = glass_card(
            "4. بعد النفط",
            body="إيرادات جديدة",
            accent=CORAL,
            icon_name="cash-stack",
            width=5.35,
            min_height=1.20,
            height_budget=1.80,
            title_size=38,
            body_size=38,
            accent_bar="right",
        )
        equalize_card_heights([g1, g2, g3, g4])
        grid.grid_2x2([g1, g2, g3, g4], h_buff=0.28, v_buff=0.08, header_mob=hdr, gap=0.12)
        return plate, hdr, (g1, g2, g3, g4)

    def construct(self):
        plate, hdr, (g1, g2, g3, g4) = self.build()
        chunks = [hdr, g1, g2, g3, g4]

        def _animate(scene, _placed_head):
            kb_wait(scene, plate, "s08.citizen")
            scene.play(
                pop_in(hdr, shift=UP * 0.14),
                pop_in(g1, shift=UP * 0.14),
                pop_in(g2, shift=UP * 0.14),
                plate.animate.scale(1.04),
                run_time=scene.dur("s08.citizen", cap=1.0),
            )
            kb_wait(scene, plate, "s08.path")
            scene.play(
                pop_in(g3, shift=UP * 0.14),
                pop_in(g4, shift=UP * 0.14),
                run_time=scene.dur("s08.path", cap=1.1),
                rate_func=ease_out_cubic,
            )
            kb_wait(scene, plate, "s08.door")
            lock_2d_hud(scene, plate, *chunks)
            store_shot(scene, Group(plate, *chunks))

        cine(
            self,
            plate,
            None,
            chunks,
            mode="custom",
            begin_cue="s08.plate",
            end_cue="s08.out",
            animate_fn=_animate,
            hud_mobs=chunks,
        )


__all__ = [
    "S01Hook",
    "S02NoLaw",
    "S03Pocket",
    "S04Dollar",
    "S05Gtmi",
    "S06Title",
    "S07NameShrink",
    "S08PaperMaze",
    "cue_word_timestamps",
    "kpi_row_rtl",
]
