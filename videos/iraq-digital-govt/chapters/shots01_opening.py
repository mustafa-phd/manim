"""Chapter 1 (S01–S08) — Ground-up RTL Documentary Rebuild.

Every shot is composed cleanly from scratch on `RTLGrid` within strict 10% margins /
80% safe content width (`SAFE_CONTENT_WIDTH = 11.38`, `SIDE_MARGIN = 1.42`), enforcing:
- Unified institutional focus on وزارة الاقتصاد الرقمي والحوكمة (zero unrelated app/cloud spam)
- Clear Primary > Secondary visual & typographic scale hierarchy in RTL (Primary = RIGHT, Secondary = LEFT)
- Crisp dual-color single-baseline RTL metric lockups (`590 قرار وزاري` / `76 قرار نيابي`)
- Commanding enlarged 2:3 speaker portraits filling the 80% safe canvas with zero icon clutter
- Full-frame GTMI 2025 speedometer gauges with side-placed RTL labels for neighbors
- Seamless 4K Babylonian cuneiform clay tablet (RIGHT) into CPU processor (LEFT) composite
- Clean box-free split-page contrast with crisp vertical divider for `S07NameShrink`
"""
from __future__ import annotations

from functools import partial
from pathlib import Path

from episode_facts import CABINET_DECISION_AR, GTMI_IRAQ_SCORE
from manim import DOWN, RIGHT, UP, Group, ImageMobject, Line, SurroundingRectangle, VGroup
from manim.utils.rate_functions import ease_out_cubic

from chapters._helpers import (
    ChapterPlateEngine,
    ar_bullets,
    ar_numbered_list,
    ar_title,
    chapter_plate,
    cue_word_timestamps,
    framed_portrait_clean,
    icon_label_block,
    kpi_row_rtl,
    lock_2d_hud,
    rtl_grid,
    rtl_stack,
)
from components import ShotScene
from components.arabic import pop_in
from components.badges import build_inline_metric_unit, divider, fit_arabic_text
from components.charts import animate_speedometer_gauge, speedometer_gauge
from components.shot_helpers import cine, kb_wait
from components.tokens import C, SAFE_CONTENT_WIDTH
from pipeline.common import CORAL, GOLD, GREEN, SKY, TEAL, ensure_logo, store_shot

_plate = partial(chapter_plate, engine=None)
_ROOT_PLATES = ChapterPlateEngine("", cache_subdir="graded", center_mode=False)
_REPO_ROOT = Path(__file__).resolve().parents[3]
_MINISTRY_EMBLEM_PATH = _REPO_ROOT / "assets" / "emblems" / "modeg-icon.jpg"


def _ministry_emblem_plaque(height: float = 3.95, border: str = GOLD):
    """Crisp bordered institutional emblem plaque for وزارة الاقتصاد الرقمي والحوكمة."""
    img = ImageMobject(str(_MINISTRY_EMBLEM_PATH))
    img.scale_to_fit_height(height)
    frame = SurroundingRectangle(
        img,
        buff=0.03,
        color=border,
        stroke_width=8,
        corner_radius=0.16,
    )
    return Group(img, frame)


class S01Hook(ShotScene):
    """0–20s opening hook: authoritative institutional framing of وزارة الاقتصاد الرقمي والحوكمة
    over Baghdad's Tigris skyline with official Ministry emblem on RIGHT and clear stakes on LEFT."""

    PRIMARY_PLATE = "baghdad_clean.jpg"

    def build(self):
        plate = _plate(S01Hook.PRIMARY_PLATE, darken=0.34, tint=0.30)
        grid = rtl_grid()
        hdr = grid.header_zone(
            "وزارة الحوكمة والاقتصاد الرقمي",
            accent=GOLD,
            title_size=50,
        )

        emblem = _ministry_emblem_plaque(height=3.35, border=GOLD)

        ministry_name = ar_title(
            "معاملتك وفلوسك على المحك",
            size=42,
            color=GOLD,
            max_width=7.45,
            alignment="RIGHT",
            max_lines=1,
            strict_single_line=True,
        )
        rule = divider(color=GOLD, width=7.30, stroke_width=3.5, opacity=0.85)
        stakes = ar_bullets(
            [
                "تختصر الورق والمراجعات؟",
                "أم تفرض رسوماً ومناصب؟",
            ],
            size=38,
            color=C.CREAM,
            bullet_color=TEAL,
            max_width=7.45,
            item_buff=0.28,
        )
        loop_line = fit_arabic_text(
            "منو يدفع… ومنو يستفيد؟",
            max_width=7.45,
            size=40,
            color=C.GOLD_LIGHT,
            bg=C.BG,
            max_lines=1,
            aligned_edge=RIGHT,
            strict_single_line=True,
        )
        left_col = rtl_stack(ministry_name, rule, stakes, loop_line, buff=0.28, aligned_edge=RIGHT)
        split = grid.split(
            emblem,
            left_col,
            buff=0.42,
            header_mob=hdr,
            gap=0.18,
            equalize_heights=False,
            enforce_hierarchy=False,
        )
        return plate, hdr, (emblem, ministry_name, rule, stakes, loop_line, split)

    def construct(self):
        plate, hdr, (emblem, ministry_name, rule, stakes, loop_line, _split) = self.build()
        identity_grp = Group(ministry_name, rule)
        chunks = [hdr, emblem, identity_grp, stakes, loop_line]

        def _animate(scene, _placed_head):
            if hasattr(scene, "cue_sound"):
                scene.cue_sound("hero_pop", label="S01Hook.frame1_impact", at=0.0)
            scene.add(plate)
            ensure_logo(scene)
            lock_2d_hud(scene, plate)

            cue_times = getattr(scene, "cue_times", {})
            frame1_rt = scene.dur("s01.plate", cap=0.40) if "s01.plate" in cue_times else 0.40
            scene.play(
                pop_in(hdr, shift=UP * 0.14),
                pop_in(emblem, shift=UP * 0.16),
                pop_in(identity_grp, shift=UP * 0.14),
                plate.animate.scale(1.03),
                run_time=frame1_rt,
                rate_func=ease_out_cubic,
            )
            lock_2d_hud(scene, hdr, emblem, identity_grp)

            if "s01.google_cloud" in cue_times:
                kb_wait(scene, plate, "s01.google_cloud")
                rt = scene.dur("s01.google_cloud", cap=0.50)
            else:
                rt = 0.50
            scene.play(pop_in(stakes, shift=UP * 0.14), run_time=rt, rate_func=ease_out_cubic)
            lock_2d_hud(scene, stakes)

            if "s01.loop" in cue_times:
                kb_wait(scene, plate, "s01.loop")
                loop_rt = scene.dur("s01.loop", cap=0.80)
            else:
                loop_rt = 0.70
            if hasattr(scene, "cue_sound"):
                scene.cue_sound("alert", label="S01Hook.zeigarnik_open_loop")
            scene.play(
                pop_in(loop_line, shift=UP * 0.16),
                run_time=loop_rt,
                rate_func=ease_out_cubic,
            )
            lock_2d_hud(scene, loop_line)
            store_shot(scene, Group(plate, *chunks))

        cine(self, plate, None, chunks, mode="custom", animate_fn=_animate, end_cue="s01.out")


class S02NoLaw(ShotScene):
    """Legal foundation contrast: crisp dual-color single-baseline `590 قرار وزاري` (primary)
    and `76 قرار نيابي` (secondary, number first on RIGHT) above two clean legal/cost gaps."""

    PRIMARY_PLATE = "ch11_14/s113_draft_three_month_deadline.jpg"

    def build(self):
        plate = _plate(S02NoLaw.PRIMARY_PLATE, darken=0.38, tint=0.28)
        grid = rtl_grid()
        hdr = grid.header_zone(
            "شنو سند الوزارة القانوني؟",
            accent=GOLD,
            title_size=52,
        )

        primary_metric, _v1, _u1 = build_inline_metric_unit(
            CABINET_DECISION_AR,
            unit="قرار وزاري",
            value_size=76,
            unit_size=52,
            value_color=GOLD,
            unit_color=C.CREAM,
            max_width=SAFE_CONTENT_WIDTH,
            buff=0.40,
            strict=True,
        )
        secondary_metric, _v2, _u2 = build_inline_metric_unit(
            "76",
            unit="قرار نيابي",
            value_size=52,
            unit_size=40,
            value_color=SKY,
            unit_color=C.TEXT_SOFT,
            max_width=SAFE_CONTENT_WIDTH,
            buff=0.34,
            strict=True,
        )
        metrics_block = rtl_stack(primary_metric, secondary_metric, buff=0.32, aligned_edge=RIGHT)

        rule = divider(color=GOLD, width=SAFE_CONTENT_WIDTH - 0.16, stroke_width=3.5, opacity=0.85)

        gap_right = fit_arabic_text(
            "بلا قانون خاص",
            max_width=5.25,
            size=42,
            color=CORAL,
            bg=C.BG,
            max_lines=1,
            aligned_edge=RIGHT,
            strict_single_line=True,
        )
        v_sep = Line(UP * 0.42, DOWN * 0.42, color=C.BORDER, stroke_width=2.5, stroke_opacity=0.80)
        gap_left = fit_arabic_text(
            "بلا كلفة معلنة",
            max_width=5.25,
            size=42,
            color=CORAL,
            bg=C.BG,
            max_lines=1,
            aligned_edge=RIGHT,
            strict_single_line=True,
        )
        gaps_row = VGroup(gap_left, v_sep, gap_right).arrange(RIGHT, buff=0.48)

        body = rtl_stack(metrics_block, rule, gaps_row, buff=0.44, aligned_edge=RIGHT)
        grid.place_in_body(body, header_mob=hdr, gap=0.22, align="CENTER", valign="CENTER")
        return plate, hdr, (metrics_block, rule, gaps_row, body)

    def construct(self):
        plate, hdr, (metrics_block, rule, gaps_row, _body) = self.build()
        chunks = [hdr, metrics_block, rule, gaps_row]

        def _animate(scene, _placed_head):
            kb_wait(scene, plate, "s02.doc")
            scene.play(pop_in(hdr, shift=UP * 0.14), run_time=scene.dur("s02.doc", cap=0.75))
            kb_wait(scene, plate, "s02.hero")
            scene.play(
                pop_in(metrics_block, shift=UP * 0.16),
                run_time=scene.dur("s02.hero", cap=1.1),
                rate_func=ease_out_cubic,
            )
            kb_wait(scene, plate, "s02.out")
            scene.play(
                pop_in(rule, shift=UP * 0.08),
                pop_in(gaps_row, shift=UP * 0.14),
                run_time=min(0.60, scene.dur("s02.out")),
            )
            lock_2d_hud(scene, plate, *chunks)
            store_shot(scene, Group(plate, *chunks))

        cine(self, plate, None, chunks, mode="custom", begin_cue="s02.plate", animate_fn=_animate)


class S03Pocket(ShotScene):
    """Pocket impact & administrative expansion warning: commanding enlarged portrait
    of MP Hayam Al-Yasiri on RIGHT, structured zero-clutter typography filling 80% safe width."""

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
            width=3.00,
            height=4.50,
            border=CORAL,
            border_width=10,
            focus=(0.5, 0.20),
        )
        speaker_name = ar_title(
            "هيام الياسري",
            size=50,
            color=C.CREAM,
            max_width=7.65,
            alignment="RIGHT",
            max_lines=1,
            strict_single_line=True,
        )
        speaker_role = fit_arabic_text(
            "نائبة ووزيرة اتصالات سابقة",
            max_width=7.65,
            size=38,
            color=GOLD,
            bg=C.BG,
            max_lines=1,
            aligned_edge=RIGHT,
            strict_single_line=True,
        )
        rule = divider(color=CORAL, width=7.55, stroke_width=3.5, opacity=0.85)
        points = ar_bullets(
            [
                "رسوم ترفع كلفة التوصيل",
                "مناصب ومخصصات جديدة",
                "عبء مباشر على جيبك",
            ],
            size=38,
            color=C.CREAM,
            bullet_color=CORAL,
            max_width=7.65,
            item_buff=0.30,
        )
        left_col = rtl_stack(speaker_name, speaker_role, rule, points, buff=0.22, aligned_edge=RIGHT)
        split = grid.speaker_split(
            portrait,
            left_col,
            portrait_side="RIGHT",
            buff=0.55,
            header_mob=hdr,
            gap=0.14,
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
    """Minister's 'second after oil' pledge framed by the episode's 3-test framework:
    commanding enlarged portrait on RIGHT, clean numbered hierarchy filling 80% safe width."""

    def build(self):
        plate = _plate("ch02_04/iraqi_dinar_bundles_crop.jpg", darken=0.34, tint=0.26)
        grid = rtl_grid()
        hdr = grid.header_zone(
            "الثانية بعد النفط؟",
            accent=GOLD,
            title_size=56,
        )

        portrait = framed_portrait_clean(
            "محمد صاحب الدراجي",
            width=3.00,
            height=4.50,
            border=GOLD,
            border_width=10,
            focus=(0.5, 0.22),
        )
        speaker_name = ar_title(
            "محمد صاحب الدراجي",
            size=50,
            color=C.CREAM,
            max_width=7.75,
            alignment="RIGHT",
            max_lines=1,
            strict_single_line=True,
        )
        speaker_role = fit_arabic_text(
            "وزير الاقتصاد الرقمي",
            max_width=7.75,
            size=38,
            color=GOLD,
            bg=C.BG,
            max_lines=1,
            aligned_edge=RIGHT,
            strict_single_line=True,
        )
        rule = divider(color=GOLD, width=7.65, stroke_width=3.5, opacity=0.85)
        tests_list = ar_numbered_list(
            [
                "الحساب: تكفي الأرقام؟",
                "القانون على الأرض",
                "معاملة من الموبايل",
            ],
            size=38,
            color=C.CREAM,
            num_color=GOLD,
            badge_fill=C.SURFACE_CARD,
            max_width=7.75,
            item_buff=0.22,
        )
        left_col = rtl_stack(speaker_name, speaker_role, rule, tests_list, buff=0.18, aligned_edge=RIGHT)
        split = grid.speaker_split(
            portrait,
            left_col,
            portrait_side="RIGHT",
            buff=0.55,
            header_mob=hdr,
            gap=0.14,
        )
        return plate, hdr, (left_col, portrait, split)

    def construct(self):
        plate, hdr, (left_col, portrait, _split) = self.build()
        chunks = [hdr, portrait, left_col]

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
                pop_in(left_col, shift=UP * 0.16),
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
    """World Bank GTMI 2025 benchmark via full-frame speedometer gauges:
    enlarged Iraq gauge (46.4, no redundant 'العراق' label) on RIGHT;
    enlarged Saudi Arabia (+99.5) and Jordan (+91) stacked on LEFT with country names
    positioned to the RIGHT of each dial in RTL."""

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
            label=None,
            max_value=100.0,
            value_text=f"{GTMI_IRAQ_SCORE:.1f}",
            is_percent=False,
            size="hero",
            radius=2.45,
            arc_span_deg=210.0,
            color=GOLD,
            value_size=82,
        )
        saudi_gauge = speedometer_gauge(
            99.64,
            "السعودية",
            max_value=100.0,
            value_text="+99.5",
            is_percent=False,
            size="compact",
            radius=1.28,
            arc_span_deg=200.0,
            color=GREEN,
            value_size=48,
            label_size=42,
            label_position="right",
            label_buff=0.30,
        )
        jordan_gauge = speedometer_gauge(
            91.40,
            "الأردن",
            max_value=100.0,
            value_text="+91",
            is_percent=False,
            size="compact",
            radius=1.28,
            arc_span_deg=200.0,
            color=SKY,
            value_size=48,
            label_size=42,
            label_position="right",
            label_buff=0.30,
        )
        left_stack = Group(saudi_gauge, jordan_gauge).arrange(DOWN, buff=0.28, aligned_edge=RIGHT)
        split = grid.split(
            iraq_gauge,
            left_stack,
            buff=0.52,
            header_mob=hdr,
            gap=0.14,
            equalize_heights=False,
            enforce_hierarchy=False,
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
    """Zero-box seamless 16:9 photographic composite of a Babylonian cuneiform clay tablet
    (RIGHT) blending smoothly into a real CPU processor chip (LEFT), with exact 1-line
    canonical Arabic tagline anchored at the bottom 10% safe margin."""

    def build(self):
        plate = _ROOT_PLATES.split_rel(
            "cuneiform.jpg",
            "cpu_processor.jpg",
            darken=0.76,
            tint=0.06,
            seam=0.50,
            rfocus=(0.45, 0.44),
            lfocus=(0.50, 0.48),
            rzoom=1.06,
            lzoom=1.18,
            rsat=1.08,
            lsat=1.14,
            scrims=(("top", 0.22, 0.14), ("bottom", 0.94, 0.40)),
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
    """Box-free split-page contrast with a crisp center vertical divider:
    Parliamentary vote name (RIGHT) vs shortened official website title (LEFT),
    with primary headings visibly larger than secondary lines."""

    def build(self):
        plate = _plate("ziggurat_first.jpg", darken=0.36, tint=0.28)
        grid = rtl_grid()
        hdr = grid.header_zone(
            "ليش اختصروا اسم الوزارة؟",
            accent=CORAL,
            title_size=52,
        )

        r_head = ar_title(
            "تصويت البرلمان",
            size=54,
            color=TEAL,
            max_width=5.15,
            alignment="RIGHT",
            max_lines=1,
            strict_single_line=True,
        )
        r_rule = divider(color=TEAL, width=4.80, stroke_width=3.5, opacity=0.90)
        r_line1 = fit_arabic_text(
            "اقتصاد وحوكمة",
            max_width=5.15,
            size=38,
            color=C.CREAM,
            bg=C.BG,
            max_lines=1,
            aligned_edge=RIGHT,
            strict_single_line=True,
        )
        r_line2 = fit_arabic_text(
            "علوم وتكنولوجيا",
            max_width=5.15,
            size=38,
            color=C.TEAL_LIGHT,
            bg=C.BG,
            max_lines=1,
            aligned_edge=RIGHT,
            strict_single_line=True,
        )
        right_side = rtl_stack(r_head, r_rule, r_line1, r_line2, buff=0.28, aligned_edge=RIGHT)

        v_div = Line(UP * 1.85, DOWN * 1.85, color=GOLD, stroke_width=4.0, stroke_opacity=0.90)

        l_head = ar_title(
            "الموقع الرسمي",
            size=54,
            color=CORAL,
            max_width=5.15,
            alignment="RIGHT",
            max_lines=1,
            strict_single_line=True,
        )
        l_rule = divider(color=CORAL, width=4.80, stroke_width=3.5, opacity=0.90)
        l_line1 = fit_arabic_text(
            "اقتصاد وحوكمة",
            max_width=5.15,
            size=38,
            color=C.CREAM,
            bg=C.BG,
            max_lines=1,
            aligned_edge=RIGHT,
            strict_single_line=True,
        )
        l_line2 = fit_arabic_text(
            "حذف «العلوم»",
            max_width=5.15,
            size=38,
            color=CORAL,
            bg=C.BG,
            max_lines=1,
            aligned_edge=RIGHT,
            strict_single_line=True,
        )
        left_side = rtl_stack(l_head, l_rule, l_line1, l_line2, buff=0.28, aligned_edge=RIGHT)

        split_page = VGroup(left_side, v_div, right_side).arrange(RIGHT, buff=0.50)
        grid.place_in_body(split_page, header_mob=hdr, gap=0.22, align="CENTER", valign="CENTER")
        return plate, hdr, (right_side, v_div, left_side, split_page)

    def construct(self):
        plate, hdr, (right_side, v_div, left_side, _split_page) = self.build()
        chunks = [hdr, right_side, v_div, left_side]

        def _animate(scene, _placed_head):
            kb_wait(scene, plate, "s07.keep")
            scene.play(
                pop_in(hdr, shift=UP * 0.14),
                pop_in(right_side, shift=UP * 0.16),
                pop_in(v_div, shift=UP * 0.10),
                run_time=scene.dur("s07.keep", cap=1.0),
            )
            kb_wait(scene, plate, "s07.drop1")
            scene.play(
                pop_in(left_side, shift=UP * 0.16),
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
