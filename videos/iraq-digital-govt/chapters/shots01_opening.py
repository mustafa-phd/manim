"""Chapter 1 (S01–S08) — Ground-up RTL Studio Rebuild (Wave 25C).

Every shot is composed from scratch on `RTLGrid` with strict right-aligned
Arabic typography (>= 38pt mobile floor), SMPTE title-safe bounds, top-left
logo clearance, bottom-15% mobile caption floor clearance (`y >= -2.55`),
translucent glass cards, uniform bordered portraits, and sleek RTL gauges over
verified subject-matched 4K photography.
"""
from __future__ import annotations

from episode_facts import GTMI_IRAQ_SCORE
from manim import RIGHT, UP, Group, ThreeDScene
from manim.utils.rate_functions import ease_out_cubic

from chapters._helpers import (
    ar_numbered_list,
    comparison_columns,
    cue_word_timestamps,
    gauge_rtl,
    glass_card,
    kpi_badge,
    kpi_row_rtl,
    lock_2d_hud,
    rtl_grid,
    rtl_row,
    rtl_stack,
)
from components.arabic import pop_in
from components.realmedia import bg
from components.shot_helpers import cine, kb_wait, mobile_portrait_card
from components.sync import ShotScene
from components.tokens import C
from pipeline.common import CORAL, GOLD, SKY, TEAL, ensure_logo, store_shot

CREAM = C.CREAM


def _plate(name: str, *, darken: float = 0.40, tint: float = 0.28):
    return bg(
        name,
        darken=darken,
        tint=tint,
        scrims=(("top", 0.88, 0.46), ("bottom", 0.90, 0.52)),
    )


class S01Hook(ShotScene, ThreeDScene):
    """0–20s opening hook: citizen transactions & money at stake, 3 headline
    promises (عراق باس / الحوسبة السحابية / كوكل كلاود), and Zeigarnik open loop."""

    REPLACED_LEGACY_PLATE = "oil.jpg"
    PRIMARY_PLATE = "ch02_04/scene_s09.jpg"

    def build(self):
        plate = _plate(S01Hook.PRIMARY_PLATE, darken=0.38, tint=0.26)
        grid = rtl_grid()
        hdr = grid.header_zone(
            "معاملتك وفلوسك على المحك",
            kicker="وزارة الاقتصاد الرقمي والحوكمة",
            accent=GOLD,
            title_size=44,
        )

        c_pass = glass_card(
            "عراق باس",
            body="تطبيق موحد",
            accent=TEAL,
            icon_name="phone-fill",
            width=3.35,
            min_height=1.55,
            height_budget=2.15,
            title_size=38,
            body_size=38,
            accent_bar="top",
        )
        c_cloud = glass_card(
            "السحابة الوطنية",
            body="توطين البيانات",
            accent=SKY,
            icon_name="cloud-fill",
            width=3.45,
            min_height=1.55,
            height_budget=2.15,
            title_size=38,
            body_size=38,
            accent_bar="top",
        )
        c_google = glass_card(
            "كوكل كلاود",
            body="مذكرات تفاهم",
            accent=GOLD,
            icon_name="hdd-stack-fill",
            width=3.35,
            min_height=1.55,
            height_budget=2.15,
            title_size=38,
            body_size=38,
            accent_bar="top",
        )
        promises = rtl_row(c_pass, c_cloud, c_google, buff=0.26, aligned_edge=UP)

        loop_card = glass_card(
            "الحكم: منو يدفع… ومنو يستفيد؟",
            accent=GOLD,
            icon_name="bank",
            width=10.6,
            min_height=0.85,
            height_budget=1.10,
            title_size=38,
            accent_bar="right",
            opacity=0.82,
        )

        body = rtl_stack(promises, loop_card, buff=0.22, aligned_edge=RIGHT)
        grid.place_in_body(body, header_mob=hdr, gap=0.20, align="CENTER", valign="CENTER")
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
            frame1_rt = scene.dur("s01.plate", cap=0.60) if "s01.plate" in cue_times else 0.75
            scene.play(
                pop_in(hdr, shift=UP * 0.16),
                plate.animate.scale(1.03),
                run_time=frame1_rt,
                rate_func=ease_out_cubic,
            )
            lock_2d_hud(scene, hdr)

            for ck, card in (
                ("s01.iraq_pass", c_pass),
                ("s01.cloud", c_cloud),
                ("s01.google_cloud", c_google),
            ):
                if ck in cue_times:
                    kb_wait(scene, plate, ck)
                    rt = scene.dur(ck, cap=0.45)
                else:
                    rt = 0.45
                scene.play(pop_in(card, shift=UP * 0.14), run_time=rt, rate_func=ease_out_cubic)
                lock_2d_hud(scene, card)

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


class S02NoLaw(ShotScene, ThreeDScene):
    """Legal foundation contrast: Cabinet Decision 590 + Parliamentary Decision 76
    vs absence of a published enabling statute and cost disclosure."""

    REPLACED_LEGACY_PLATE = "paper.jpg"
    PRIMARY_PLATE = "ch11_14/s113_draft_three_month_deadline.jpg"

    def build(self):
        plate = _plate(S02NoLaw.PRIMARY_PLATE, darken=0.40, tint=0.28)
        grid = rtl_grid()
        hdr = grid.header_zone(
            "شنو سند الوزارة القانوني؟",
            kicker="الأساس القانوني",
            accent=GOLD,
            title_size=44,
        )

        decree_kpi = kpi_badge(
            "590",
            "قرار وزاري",
            unit="وقرار نيابي 76",
            accent=GOLD,
            icon_name="bank2",
            value_size=64,
            label_size=38,
            width=4.0,
        )
        gaps_card = glass_card(
            "بلا قانون خاص منشور",
            bullets=[
                "بلا صلاحيات محددة",
                "بلا كلفة معلنة",
            ],
            accent=CORAL,
            icon_name="shield-slash-fill",
            width=5.6,
            min_height=2.1,
            height_budget=3.0,
            title_size=38,
            body_size=38,
            accent_bar="both",
        )
        split = grid.split(decree_kpi, gaps_card, buff=0.34, header_mob=hdr, gap=0.20)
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


class S03Pocket(ShotScene, ThreeDScene):
    """Pocket impact & administrative expansion warning with uniform bordered
    portrait of MP Hayam Al-Yasiri."""

    def build(self):
        plate = _plate("ch02_04/delivery_boxes.jpg", darken=0.38, tint=0.28)
        grid = rtl_grid()
        hdr = grid.header_zone(
            "بأي ثمن على جيبك؟",
            kicker="رسوم تطبيقات ومناصب جديدة",
            accent=CORAL,
            title_size=44,
        )

        stakes_card = glass_card(
            "مخاوف على المواطن",
            bullets=[
                "رسوم ترفع كلفة التوصيل",
                "مناصب ومخصصات جديدة",
            ],
            accent=CORAL,
            icon_name="truck",
            width=7.1,
            min_height=2.1,
            height_budget=3.1,
            title_size=38,
            body_size=38,
            accent_bar="both",
        )
        portrait = mobile_portrait_card(
            "هيام الياسري",
            "هيام الياسري",
            "وزيرة سابقة",
            width=2.05,
            height=2.15,
            border=CORAL,
            focus=(0.5, 0.20),
            caption_width=3.2,
        )
        split = grid.split(stakes_card, portrait, buff=0.40, header_mob=hdr, gap=0.20)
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


class S04Dollar(ShotScene, ThreeDScene):
    """Minister's 'second after oil' pledge framed by the episode's 3-test
    evaluation framework and uniform bordered portrait of Minister Al-Darraji."""

    def build(self):
        plate = _plate("iraqi_dinar_bundles_crop.jpg", darken=0.34, tint=0.26)
        grid = rtl_grid()
        hdr = grid.header_zone(
            "الثانية بعد النفط؟",
            kicker="الوزير گال: هذا مو طموح، واجب",
            accent=GOLD,
            title_size=48,
        )

        tests_list = ar_numbered_list(
            [
                "الحساب: هل تكفي الأرقام؟",
                "القانون على الأرض",
                "معاملة تخلص من الموبايل",
            ],
            size=38,
            color=CREAM,
            num_color=GOLD,
            max_width=6.8,
            item_buff=0.26,
        )
        portrait = mobile_portrait_card(
            "محمد صاحب الدراجي",
            "محمد الدراجي",
            "وزير الاقتصاد",
            width=2.35,
            height=2.25,
            border=GOLD,
            focus=(0.5, 0.22),
            caption_width=3.6,
        )
        split = grid.split(tests_list, portrait, buff=0.55, header_mob=hdr, gap=0.28)
        return plate, hdr, (tests_list, portrait, split)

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


class S05Gtmi(ShotScene, ThreeDScene):
    """World Bank GTMI 2025 score (46.42/100) with crisp RTL donut gauge paired
    with translucent context card over modern datacenter photo."""

    def build(self):
        plate = _plate("ch11_14/datacenter.jpg", darken=0.40, tint=0.28)
        grid = rtl_grid()
        hdr = grid.header_zone(
            "العراق أقل من النصف",
            kicker="مؤشر البنك الدولي للحكومة الرقمية 2025",
            accent=GOLD,
            title_size=44,
        )

        info = glass_card(
            "المجموعة المتوسطة",
            bullets=[
                "حوالي 46.4 درجة من 100",
                "الواجهات أقوى من الحوكمة وراها",
            ],
            accent=GOLD,
            icon_name="globe2",
            width=7.4,
            min_height=2.2,
            height_budget=3.2,
            title_size=38,
            body_size=38,
            accent_bar="both",
        )

        gauge = gauge_rtl(
            GTMI_IRAQ_SCORE,
            "درجة العراق",
            max_value=100.0,
            value_text="46.4",
            is_percent=False,
            radius=1.12,
            stroke_width=18.0,
            color=GOLD,
            value_size=42,
            label_size=38,
        )
        split = grid.split(info, gauge, buff=0.55, header_mob=hdr, gap=0.22)
        return plate, hdr, (info, gauge, split)

    def construct(self):
        plate, hdr, (info, gauge, _split) = self.build()
        chunks = [hdr, info, gauge]

        def _animate(scene, _placed_head):
            kb_wait(scene, plate, "s05.iraq.name")
            scene.play(
                pop_in(hdr, shift=UP * 0.14),
                pop_in(info, shift=UP * 0.14),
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


class S06Title(ShotScene, ThreeDScene):
    """Clay tablet to digital state identity quote comparison over authentic
    cuneiform tablet photography."""

    def build(self):
        plate = _plate("cuneiform.jpg", darken=0.38, tint=0.24)
        grid = rtl_grid()
        hdr = grid.header_zone(
            "«حيث بدأت الكتابة»",
            kicker="هوية منقولة بلا مصدر رسمي",
            accent=GOLD,
            title_size=48,
        )

        cols = comparison_columns(
            "ألواح الطين",
            "الدولة الرقمية",
            right_items=[
                "هنا انولدت الكتابة",
                "عبارة بلا مصدر رسمي",
            ],
            left_items=[
                "الحكم مو بالعبارة",
                "المواطن بعده بين ورق",
            ],
            right_accent=GOLD,
            left_accent=TEAL,
            right_icon="journal-text",
            left_icon="cpu-fill",
            col_width=5.15,
            min_height=2.6,
            buff=0.42,
        )
        grid.place_in_body(cols, header_mob=hdr, gap=0.32)
        return plate, hdr, (cols.right_col, cols.left_col, cols)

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


class S07NameShrink(ShotScene, ThreeDScene):
    """Parliamentary vote name (including Science & Technology) vs shortened
    official website title over Ur Ziggurat plate."""

    def build(self):
        plate = _plate("ziggurat_first.jpg", darken=0.38, tint=0.28)
        grid = rtl_grid()
        hdr = grid.header_zone(
            "ليش اختصروا اسم الوزارة؟",
            kicker="تصويت البرلمان — 15 تشرين الأول 2026",
            accent=CORAL,
            title_size=44,
        )

        cols = comparison_columns(
            "تصويت البرلمان",
            "الموقع الرسمي",
            right_items=[
                "الاقتصاد والحوكمة",
                "العلوم والتكنولوجيا",
            ],
            left_items=[
                "الاقتصاد والحوكمة",
                "حذف «العلوم» بلا سبب",
            ],
            right_accent=TEAL,
            left_accent=CORAL,
            right_icon="bank2",
            left_icon="exclamation-triangle-fill",
            col_width=5.35,
            min_height=2.2,
            height_budget=3.1,
            buff=0.34,
        )
        grid.place_in_body(cols, header_mob=hdr, gap=0.20)
        return plate, hdr, (cols.right_col, cols.left_col, cols)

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


class S08PaperMaze(ShotScene, ThreeDScene):
    """Citizen paper maze transitioning to the 4 scattered ministry goals
    mapped from ministerial statements."""

    def build(self):
        plate = _plate("ch08_10/archive_shelves.jpg", darken=0.40, tint=0.32)
        grid = rtl_grid()
        hdr = grid.header_zone(
            "أهداف الوزارة الأربعة",
            kicker="من متاهة الورق إلى اختبار كل هدف",
            accent=GOLD,
            title_size=44,
        )

        g1 = glass_card(
            "1. عراق باس",
            body="تطبيق موحد",
            accent=TEAL,
            icon_name="phone-fill",
            width=5.1,
            min_height=1.25,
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
            width=5.1,
            min_height=1.25,
            height_budget=1.80,
            title_size=38,
            body_size=38,
            accent_bar="right",
        )
        g3 = glass_card(
            "3. توطين البيانات",
            body="سحابة وطنية",
            accent=SKY,
            icon_name="cloud-fill",
            width=5.1,
            min_height=1.25,
            height_budget=1.80,
            title_size=38,
            body_size=38,
            accent_bar="right",
        )
        g4 = glass_card(
            "4. الثانية بعد النفط",
            body="إيرادات جديدة",
            accent=CORAL,
            icon_name="cash-stack",
            width=5.1,
            min_height=1.25,
            height_budget=1.80,
            title_size=38,
            body_size=38,
            accent_bar="right",
        )
        grid.grid_2x2([g1, g2, g3, g4], h_buff=0.36, v_buff=0.14, header_mob=hdr, gap=0.18)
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
