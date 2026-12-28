"""Chapter 1 (S01–S08) — Ground-up RTL Studio Rebuild (Wave 34D).

Every shot is composed from scratch on `RTLGrid` within strict 10% side margins /
80% safe width (`SAFE_CONTENT_WIDTH = 11.38`, `SIDE_MARGIN = 1.42`) and above the
bottom-15% mobile caption floor (`y >= -2.55`), enforcing:
- Strict Primary > Secondary visual & typographic scale hierarchy
- Strict RTL spatial hierarchy (Primary = RIGHT, Secondary = LEFT)
- Atomic same-line 1.33x icon+text alignment and zero 2-line wrapping on
  single-line headings, subtitles, bullets, and dual-color inline metric+unit lockups
- Open ~210° `speedometer_gauge` + `animate_speedometer_gauge` for GTMI 2025
- Seamless zero-box blended 16:9 photographic composite for `S06Title`
"""
from __future__ import annotations

from functools import partial

from episode_facts import CABINET_DECISION_AR, GTMI_IRAQ_SCORE
from manim import DOWN, RIGHT, UP, Group
from manim.utils.rate_functions import ease_out_cubic

from chapters._helpers import (
    ChapterPlateEngine,
    ar_title,
    chapter_plate,
    cue_word_timestamps,
    framed_portrait_clean,
    glass_card,
    icon_label_block,
    icon_label_list,
    kpi_badge,
    kpi_row_rtl,
    lock_2d_hud,
    rtl_grid,
    rtl_stack,
)
from components import ShotScene
from components.arabic import pop_in
from components.cards import card_row
from components.charts import animate_speedometer_gauge, speedometer_gauge
from components.shot_helpers import cine, kb_wait
from components.tokens import C, SAFE_CONTENT_WIDTH
from pipeline.common import CORAL, GOLD, GREEN, SKY, TEAL, ensure_logo, store_shot

_plate = partial(chapter_plate, engine=None)
_ROOT_PLATES = ChapterPlateEngine("", cache_subdir="graded", center_mode=False)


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
            title_size=52,
        )

        c_pass = icon_label_block(
            "عراق باس",
            subtitle="تطبيق موحد",
            accent=TEAL,
            icon_name="phone-fill",
            max_width=5.30,
            title_size=44,
            sub_size=38,
        )
        c_cloud = icon_label_block(
            "السحابة",
            subtitle="سحابة وطنية",
            accent=SKY,
            icon_name="cloud-fill",
            max_width=5.30,
            title_size=44,
            sub_size=38,
        )
        c_google = icon_label_block(
            "كوكل كلاود",
            subtitle="اتفاقيات سحابية",
            accent=GOLD,
            icon_name="hdd-stack-fill",
            max_width=10.8,
            title_size=44,
            sub_size=38,
        )
        top_promises = Group(c_cloud, c_pass).arrange(RIGHT, buff=0.90, aligned_edge=UP)

        loop_card = glass_card(
            "الحكم: منو يدفع… ومنو يستفيد؟",
            accent=GOLD,
            icon_name="bank",
            width=11.0,
            min_height=0.95,
            height_budget=1.18,
            title_size=40,
            accent_bar="right",
        )

        body = rtl_stack(top_promises, c_google, loop_card, buff=0.20, aligned_edge=RIGHT)
        grid.place_in_body(body, header_mob=hdr, gap=0.14, align="CENTER", valign="CENTER")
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
    """Legal foundation contrast: dual-color single-line 590 + قرار وزاري KPI
    on RIGHT vs absence of an enabling statute on LEFT."""

    REPLACED_LEGACY_PLATE = "paper.jpg"
    PRIMARY_PLATE = "ch11_14/s113_draft_three_month_deadline.jpg"

    def build(self):
        plate = _plate(S02NoLaw.PRIMARY_PLATE, darken=0.40, tint=0.28)
        grid = rtl_grid()
        hdr = grid.header_zone(
            "شنو سند الوزارة القانوني؟",
            accent=GOLD,
            title_size=52,
        )

        decree_kpi = kpi_badge(
            CABINET_DECISION_AR,
            "وقرار نيابي 76",
            unit="قرار وزاري",
            accent=GOLD,
            value_color=GOLD,
            unit_color=C.CREAM,
            icon_name="bank2",
            value_size=64,
            label_size=38,
            width=8.80,
        )
        g_law = icon_label_block(
            "بلا قانون خاص",
            accent=CORAL,
            icon_name="shield-fill-x",
            max_width=5.30,
            title_size=38,
        )
        g_cost = icon_label_block(
            "بلا كلفة معلنة",
            accent=CORAL,
            icon_name="cash-coin",
            max_width=5.30,
            title_size=38,
        )
        gaps_card = Group(g_cost, g_law).arrange(RIGHT, buff=0.65)
        split = rtl_stack(decree_kpi, gaps_card, buff=0.38, aligned_edge=RIGHT)
        grid.place_in_body(split, header_mob=hdr, gap=0.22, align="CENTER", valign="CENTER")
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
    """Pocket impact & administrative expansion warning: large 1-line title,
    MP Hayam Al-Yasiri portrait on RIGHT, speaker name prominent, concise
    single-line icon+text list items on LEFT."""

    def build(self):
        plate = _plate("ch02_04/delivery_boxes.jpg", darken=0.38, tint=0.28)
        grid = rtl_grid()
        hdr = grid.header_zone(
            "بأي ثمن على جيبك؟",
            accent=CORAL,
            title_size=56,
        )

        portrait = framed_portrait_clean(
            "هيام الياسري",
            width=2.56,
            height=3.84,
            border=CORAL,
            border_width=10,
            focus=(0.5, 0.20),
        )
        speaker_name = ar_title(
            "هيام الياسري",
            size=44,
            color=C.CREAM,
            max_width=7.9,
            alignment="RIGHT",
            max_lines=1,
            strict_single_line=True,
        )
        points = icon_label_list(
            [
                {"icon": "person-badge-fill", "title": "وزيرة اتصالات سابقة", "accent": GOLD},
                {"icon": "truck", "title": "رسوم ترفع التوصيل", "accent": CORAL},
                {"icon": "building-fill", "title": "مناصب ومخصصات جديدة", "accent": CORAL},
            ],
            accent=CORAL,
            title_size=38,
            max_width=7.9,
            buff=0.22,
            item_buff=0.22,
            with_badge=False,
        )
        left_col = rtl_stack(speaker_name, points, buff=0.20, aligned_edge=RIGHT)
        split = grid.speaker_split(
            portrait,
            left_col,
            portrait_side="RIGHT",
            buff=0.50,
            header_mob=hdr,
            gap=0.18,
        )
        return plate, hdr, (left_col, portrait, split)

    def construct(self):
        plate, hdr, (left_col, portrait, _split) = self.build()
        chunks = [hdr, portrait, left_col]

        def _animate(scene, _placed_head):
            ensure_logo(scene)
            kb_wait(scene, plate, "s03.q")
            scene.play(
                pop_in(hdr, shift=UP * 0.14),
                pop_in(portrait, shift=UP * 0.16),
                plate.animate.scale(1.04),
                run_time=scene.dur("s03.q", cap=1.1),
                rate_func=ease_out_cubic,
            )
            kb_wait(scene, plate, "s03.lab")
            scene.play(
                pop_in(left_col, shift=UP * 0.16),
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
    framework strictly within 80% safe width, upgraded portrait on RIGHT,
    and single-line atomic icon+text rows on LEFT."""

    def build(self):
        plate = _plate("ch02_04/iraqi_dinar_bundles_crop.jpg", darken=0.34, tint=0.26)
        grid = rtl_grid()
        hdr = grid.header_zone(
            "الثانية بعد النفط؟",
            accent=GOLD,
            title_size=54,
        )

        portrait = framed_portrait_clean(
            "محمد صاحب الدراجي",
            width=2.56,
            height=3.84,
            border=GOLD,
            border_width=10,
            focus=(0.5, 0.22),
        )
        speaker_note = icon_label_block(
            "الوزير محمد الدراجي",
            accent=GOLD,
            icon_name="person-badge-fill",
            max_width=8.0,
            title_size=42,
            with_badge=False,
        )
        tests_list = icon_label_list(
            [
                {"icon": "calculator-fill", "title": "الحساب: هل تكفي الأرقام؟", "accent": GOLD},
                {"icon": "bank2", "title": "القانون على الأرض", "accent": TEAL},
                {"icon": "phone-fill", "title": "معاملة تخلص من الموبايل", "accent": SKY},
            ],
            accent=GOLD,
            title_size=38,
            max_width=8.0,
            buff=0.22,
            item_buff=0.22,
            with_badge=False,
        )
        left_col = rtl_stack(speaker_note, tests_list, buff=0.18, aligned_edge=RIGHT)
        split = grid.speaker_split(
            portrait,
            left_col,
            portrait_side="RIGHT",
            buff=0.48,
            header_mob=hdr,
            gap=0.16,
        )
        return plate, hdr, (left_col, portrait, split)

    def construct(self):
        plate, hdr, (tests_list, portrait, _split) = self.build()
        chunks = [hdr, portrait, tests_list]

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
    """World Bank GTMI 2025 benchmark via open ~210° speedometer gauges:
    Iraq (46.4) LARGE on RIGHT; Saudi Arabia (+99.5) TOP-LEFT & Jordan (+91)
    BOTTOM-LEFT as TWO SMALLER stacked speedometer gauges."""

    def build(self):
        plate = _plate("ch11_14/datacenter.jpg", darken=0.40, tint=0.28)
        grid = rtl_grid()
        hdr = grid.header_zone(
            "مؤشر النضج الرقمي: العراق وجيرانه",
            accent=GOLD,
            title_size=48,
        )

        iraq_gauge = speedometer_gauge(
            GTMI_IRAQ_SCORE,
            "العراق",
            max_value=100.0,
            value_text=f"{GTMI_IRAQ_SCORE:.1f}",
            is_percent=False,
            size="hero",
            radius=1.88,
            arc_span_deg=210.0,
            color=GOLD,
            value_size=64,
            label_size=44,
        )
        saudi_gauge = speedometer_gauge(
            99.64,
            "السعودية",
            max_value=100.0,
            value_text="+99.5",
            is_percent=False,
            size="compact",
            radius=0.80,
            arc_span_deg=200.0,
            color=GREEN,
            value_size=38,
            label_size=38,
        )
        jordan_gauge = speedometer_gauge(
            91.40,
            "الأردن",
            max_value=100.0,
            value_text="+91",
            is_percent=False,
            size="compact",
            radius=0.80,
            arc_span_deg=200.0,
            color=SKY,
            value_size=38,
            label_size=38,
        )
        left_stack = Group(saudi_gauge, jordan_gauge).arrange(DOWN, buff=0.14)
        split = grid.split(
            iraq_gauge,
            left_stack,
            buff=0.85,
            header_mob=hdr,
            gap=0.14,
            equalize_heights=False,
        )
        return plate, hdr, (iraq_gauge, saudi_gauge, jordan_gauge, split)

    def construct(self):
        plate, hdr, (iraq_gauge, saudi_gauge, jordan_gauge, _split) = self.build()
        chunks = [hdr, iraq_gauge, saudi_gauge, jordan_gauge]

        def _animate(scene, _placed_head):
            kb_wait(scene, plate, "s05.iraq.name")
            scene.play(
                pop_in(hdr, shift=UP * 0.14),
                pop_in(iraq_gauge, shift=UP * 0.14),
                run_time=min(0.70, scene.dur("s05.iraq.name")),
            )
            kb_wait(scene, plate, "s05.iraq.value")
            scene.play(
                animate_speedometer_gauge(iraq_gauge, run_time=1.15),
                pop_in(saudi_gauge, shift=UP * 0.14),
                pop_in(jordan_gauge, shift=UP * 0.14),
                run_time=scene.dur("s05.iraq.value", cap=1.25),
            )
            scene.play(
                animate_speedometer_gauge(saudi_gauge, run_time=0.85),
                animate_speedometer_gauge(jordan_gauge, run_time=0.85),
                run_time=0.85,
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
    """Zero-box seamless 16:9 photographic composite of Mesopotamian clay tablet
    (RIGHT) blending smoothly into 7nm silicon CPU processor (LEFT), with exact
    1-line Arabic tagline at bottom center."""

    def build(self):
        plate = _ROOT_PLATES.split_rel(
            "cuneiform.jpg",
            "cpu_processor.jpg",
            darken=0.72,
            tint=0.12,
            seam=0.50,
            rfocus=(0.50, 0.50),
            lfocus=(0.50, 0.50),
            rsat=1.08,
            lsat=1.12,
            scrims=(("top", 0.34, 0.20), ("bottom", 0.90, 0.40)),
        )
        grid = rtl_grid()
        tagline = ar_title(
            "حيث بدأت الكتابة، تبدأ الدولة الرقمية",
            size=52,
            color=C.CREAM,
            max_width=SAFE_CONTENT_WIDTH,
            alignment="CENTER",
            max_lines=1,
            strict_single_line=True,
        )
        grid.place_in_body(tagline, header_mob=None, align="CENTER", valign="BOTTOM")
        return plate, tagline

    def construct(self):
        plate, tagline = self.build()
        chunks = [tagline]

        def _animate(scene, _placed_head):
            kb_wait(scene, plate, "s06.clay")
            scene.play(
                plate.animate.scale(1.04),
                run_time=scene.dur("s06.clay", cap=1.0),
            )
            kb_wait(scene, plate, "s06.now")
            scene.play(
                pop_in(tagline, shift=UP * 0.16),
                run_time=scene.dur("s06.now", cap=0.9),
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
            title_size=52,
        )

        r_col = glass_card(
            "اسم البرلمان",
            bullets=[
                "اقتصاد وحوكمة",
                "علوم وتكنولوجيا",
            ],
            accent=TEAL,
            icon_name="bank2",
            width=5.40,
            min_height=2.2,
            height_budget=3.0,
            title_size=42,
            body_size=38,
            single_line_bullets=True,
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
            width=5.40,
            min_height=2.2,
            height_budget=3.0,
            title_size=42,
            body_size=38,
            single_line_bullets=True,
            accent_bar="right",
            content_align="top",
        )
        cols = card_row([r_col, l_col], buff=0.28)
        grid.place_in_body(cols, header_mob=hdr, gap=0.20)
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
    """Uncluttered zero-box 4-goal summary with swapped pairs
    ('تطبيق موحد' -> 'عراق باس', 'إيرادات جديدة' -> 'بعد النفط') and
    atomic 1.33x styled icons on the same horizontal line within 80% safe width."""

    def build(self):
        plate = _plate("ch08_10/archive_shelves.jpg", darken=0.40, tint=0.32)
        grid = rtl_grid()
        hdr = grid.header_zone(
            "أهداف الوزارة الأربعة",
            accent=GOLD,
            title_size=52,
        )

        g1 = icon_label_block(
            "تطبيق موحد",
            subtitle="عراق باس",
            accent=TEAL,
            icon_name="phone-fill",
            max_width=5.30,
            title_size=44,
            sub_size=38,
            with_badge=True,
        )
        g2 = icon_label_block(
            "إيرادات جديدة",
            subtitle="بعد النفط",
            accent=CORAL,
            icon_name="cash-stack",
            max_width=5.30,
            title_size=44,
            sub_size=38,
            with_badge=True,
        )
        g3 = icon_label_block(
            "تقليل الكاش",
            subtitle="صفر نقد",
            accent=GOLD,
            icon_name="wallet-fill",
            max_width=5.30,
            title_size=44,
            sub_size=38,
            with_badge=True,
        )
        g4 = icon_label_block(
            "توطين البيانات",
            subtitle="السحابة",
            accent=SKY,
            icon_name="cloud-fill",
            max_width=5.30,
            title_size=44,
            sub_size=38,
            with_badge=True,
        )
        grid.grid_2x2(
            [g1, g2, g3, g4],
            h_buff=0.70,
            v_buff=0.52,
            header_mob=hdr,
            gap=0.28,
            equalize_heights=False,
        )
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
