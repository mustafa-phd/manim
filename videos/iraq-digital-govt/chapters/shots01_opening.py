"""Chapter 1 (S01-S08) — real-media cinematic model, S05 gauges v6 (2D HUD via register_fixed_hud).

Word-cue animation: every visual element/movement is bound to a literal
spoken word from the script (see build/cues-ch01.md). The animated scene
(anim01_opening.Chapter01) provides scene.at(cue_key) / scene.dur(cue_key)
backed by ASR word timestamps when available, provisional times otherwise.
An element appears/completes exactly at its cue word: at() syncs to the
word start, dur() spans to the next cue word start (the word's own span).
Still renders show the settled state of the same constructions.
"""
from manim import (
    DOWN,
    LEFT,
    RIGHT,
    UP,
    Create,
    Dot,
    Group,
    Line,
    ThreeDScene,
    VGroup,
    VMobject,
)
from manim.utils.rate_functions import ease_out_cubic

from components.badges import emblem_medallion
from components.shot_helpers import (
    CAPTION_SAFE_BOTTOM_BUFF,
    SMPTE_SIDE_BUFF,
    SMPTE_TOP_BUFF,
    cine,
    cue_word_timestamps,
    kb_wait,
    lock_2d_hud,
    path_mob,
    shot_big as big,
    shot_bignum as bignum,
)
from components.arabic import pop_in, write_rtl
from pipeline.common import (
    CORAL,
    GOLD,
    SKY,
    TEAL,
    deep_icon,
    ensure_logo,
    fit,
    frame_3d_safe,
    headline,
    radial_gauge_3d,
    rtl_row,
    store_shot,
)
from components.realmedia import (
    bg,
    delivery_driver_plate,
    glow,
)
from components.tokens import C

CREAM = C.CREAM


class S01Hook(ThreeDScene):
    """0-20s Extreme Hook with thumbnail continuity, Frame-1 immediate kinetic
    motion + SFX, opening 60s entity beats (عراق باس / الحوسبة السحابية / كوكل كلاود),
    and Zeigarnik Open Loop. Replaces the cluttered 5-floor building_tower_3d
    wireframe stack with a clean, ultra-simple single focal point over a 4K photo.
    """

    # Documents the disconnected oil-refinery plate replaced by the semantic
    # digital-identity / mobile-transaction 4K plate (`ch02_04/scene_s09.jpg`).
    REPLACED_LEGACY_PLATE = "oil.jpg"
    PRIMARY_PLATE = "ch02_04/scene_s09.jpg"

    def build(self):
        # Curated 4K (3840x2160) real concrete mobile-transaction photograph
        # graded with subtle dark scrims for WCAG 2.2 AA contrast (>= 4.5:1).
        plate = bg(
            S01Hook.PRIMARY_PLATE,
            darken=0.40,
            tint=0.26,
            scrims=(("top", 0.88, 0.48), ("bottom", 0.90, 0.54)),
        )

        # Soft radial dark-indigo halo for crisp foreground separation
        halo = glow((12, 2, 34), width=13.4, alpha=185)
        halo.scale_to_fit_height(6.4)
        halo.center()

        # Thumbnail-continuity primary + secondary questions (relational stack, inside SMPTE safe bounds)
        q = fit(big("تخلصك من الورق؟", size=70, color=CREAM), 9.0)
        sub_txt = fit(big("لو ترفع التوصيل؟", size=46, color=GOLD), 8.0)
        app_ic = deep_icon("mobile-screen-button", GOLD, height=0.48)
        sub = VGroup(sub_txt, app_ic).arrange(RIGHT, buff=0.22)
        copy_header = VGroup(q, sub).arrange(DOWN, buff=0.18, aligned_edge=RIGHT)
        copy_header.to_edge(UP, buff=SMPTE_TOP_BUFF).to_edge(RIGHT, buff=SMPTE_SIDE_BUFF)

        # Clean box-free focal point directly over dark-scrimmed photography (zero opaque plaque box)
        focal_row = fit(
            rtl_row(
                deep_icon("phone-fill", TEAL, height=0.68),
                big("معاملة بالموبايل", size=58, color=CREAM),
                buff=0.28,
            ),
            7.8,
        )
        focal_rule = Line(
            LEFT * 2.8, RIGHT * 2.8, color=TEAL, stroke_width=5, stroke_opacity=0.88,
        )
        focal = Group(focal_row, focal_rule).arrange(DOWN, buff=0.18)
        focal.next_to(copy_header, DOWN, buff=0.42)
        focal.set_x(0.0)

        # Zeigarnik Open Loop — clean box-free typography strictly above bottom-15% mobile caption zone
        loop_txt = fit(big("منو يدفع… ومنو يستفيد؟", size=48, color=GOLD), 8.0)
        loop_ic = deep_icon("scale-balanced", GOLD, height=0.52)
        loop_badge = rtl_row(loop_ic, loop_txt, buff=0.26)
        loop_badge.to_edge(DOWN, buff=CAPTION_SAFE_BOTTOM_BUFF + 0.22)

        return plate, None, [halo, q, sub, focal, loop_badge]

    def construct(self):
        plate, head, (halo, q, sub, focal, loop_badge) = self.build()
        chunks = [halo, q, sub, focal, loop_badge]

        def _animate(scene, placed_head):
            # Frame-1 immediate kinetic motion + SFX cue (zero initial wait() stall)
            if hasattr(scene, "cue_sound"):
                scene.cue_sound("hero_pop", label="S01Hook.frame1_impact", at=0.0)

            scene.add(plate, halo)
            ensure_logo(scene)
            lock_2d_hud(scene, plate, halo, placed_head)

            cue_times = getattr(scene, "cue_times", {})

            # Immediate Frame-1 kinetic launch: plate push-in + headline + single focal plaque
            frame1_rt = scene.dur("s01.plate", cap=0.55) if "s01.plate" in cue_times else 0.85
            q_ts = cue_word_timestamps(scene, q[0], "s01.plate", frame1_rt)
            scene.play(
                write_rtl(q[0], word_timestamps=q_ts, total_duration=frame1_rt),
                pop_in(focal, shift=UP * 0.20),
                plate.animate.scale(1.04).shift(LEFT * 0.10),
                run_time=frame1_rt,
                rate_func=ease_out_cubic,
            )
            lock_2d_hud(scene, q)

            # Opening 60s entity cue visual handlers (عراق باس / الحوسبة السحابية / كوكل كلاود)
            entity_specs = (
                ("s01.iraq_pass", "عراق باس", TEAL, "phone-fill"),
                ("s01.cloud", "الحوسبة السحابية", SKY, "cloud"),
                ("s01.google_cloud", "كوكل كلاود", GOLD, "server"),
            )
            entity_chips = [
                fit(rtl_row(deep_icon(ic, col, height=0.42), big(lbl, size=40, color=col), buff=0.16), 3.6)
                for _ck, lbl, col, ic in entity_specs
            ]
            entity_row = Group(*reversed(entity_chips)).arrange(RIGHT, buff=0.38)
            entity_row.next_to(focal, DOWN, buff=0.26)
            entity_by_cue = {
                spec[0]: chip for spec, chip in zip(entity_specs, entity_chips)
            }

            if "s01.iraq_pass" in cue_times:
                kb_wait(scene, plate, "s01.iraq_pass")
                rt = scene.dur("s01.iraq_pass", cap=0.52)
                chip = entity_by_cue["s01.iraq_pass"]
                scene.play(pop_in(chip, shift=UP * 0.14), run_time=rt, rate_func=ease_out_cubic)
                lock_2d_hud(scene, chip)
                chunks.append(chip)

            # Focal emphasis beat
            if "s01.q" in cue_times:
                kb_wait(scene, plate, "s01.q")
                q_rt = scene.dur("s01.q", cap=0.62)
            else:
                q_rt = 0.65
            scene.play(
                focal.animate.scale(1.03),
                plate.animate.scale(1.015),
                run_time=q_rt,
                rate_func=ease_out_cubic,
            )

            for ck in ("s01.cloud", "s01.google_cloud"):
                if ck in cue_times:
                    kb_wait(scene, plate, ck)
                    rt = scene.dur(ck, cap=0.38)
                    chip = entity_by_cue[ck]
                    scene.play(pop_in(chip, shift=UP * 0.14), run_time=rt, rate_func=ease_out_cubic)
                    lock_2d_hud(scene, chip)
                    chunks.append(chip)

            # Secondary thumbnail-continuity stakes beat
            if "s01.sub" in cue_times:
                kb_wait(scene, plate, "s01.sub")
                sub_rt = scene.dur("s01.sub", cap=1.0)
            else:
                sub_rt = 0.85
            scene.play(
                pop_in(sub, shift=UP * 0.18),
                run_time=sub_rt,
                rate_func=ease_out_cubic,
            )
            lock_2d_hud(scene, sub)

            # Zeigarnik Open Loop surfaced well within the first 20s
            if "s01.loop" in cue_times:
                kb_wait(scene, plate, "s01.loop")
                loop_rt = scene.dur("s01.loop", cap=0.95)
            else:
                loop_rt = 0.80
            if hasattr(scene, "cue_sound"):
                scene.cue_sound("alert", label="S01Hook.zeigarnik_open_loop")
            scene.play(
                pop_in(loop_badge, shift=UP * 0.16),
                plate.animate.shift(LEFT * 0.05),
                run_time=loop_rt,
                rate_func=ease_out_cubic,
            )
            lock_2d_hud(scene, loop_badge)

        cine(self, plate, head, chunks, mode="custom", animate_fn=_animate, end_cue="s01.out")


class S02NoLaw(ThreeDScene):
    """Box-free typographic decree hero for Decision 590 («قرار 590 — بلا قانون خاص»).

    Full-bleed clean legal gavel photograph (`ch11_14/s113_draft_three_month_deadline.jpg`)
    with rich dark scrims for WCAG 2.2 AA contrast, clean gold 590 hero, and coral no-law
    stamp directly over the photograph without boxes or cards (replaces `paper.jpg`).
    """

    # Documents the legacy English-form plate replaced by a clean text-free legal gavel photo.
    REPLACED_LEGACY_PLATE = "paper.jpg"
    PRIMARY_PLATE = "ch11_14/s113_draft_three_month_deadline.jpg"

    def build(self):
        plate = bg(
            S02NoLaw.PRIMARY_PLATE,
            darken=0.42,
            tint=0.28,
            scrims=(("top", 0.86, 0.44), ("bottom", 0.88, 0.48)),
        )
        head = headline("شنو سند الوزارة؟", size=56)
        head.head_buff = SMPTE_TOP_BUFF

        backdrop_glow = glow((12, 2, 34), width=11.5, alpha=205)
        backdrop_glow.scale_to_fit_height(5.0)
        backdrop_glow.center()

        meta = rtl_row(
            deep_icon("landmark", GOLD, height=0.44),
            big("قرار مجلس الوزراء", size=42, color=CREAM),
            buff=0.22,
        )
        hero = fit(
            rtl_row(
                big("قرار", size=82, color=CREAM),
                bignum("590", size=178, color=GOLD),
                buff=0.32,
                aligned_edge=DOWN,
            ),
            8.8,
        )
        seal = rtl_row(
            deep_icon("ban", CORAL, height=0.48),
            big("بلا قانون خاص", size=52, color=CORAL),
            buff=0.24,
        )
        attr = fit(
            rtl_row(
                big("مع قرار", size=40, color=C.GOLD_LIGHT),
                bignum("76", size=44, color=GOLD),
                buff=0.18,
            ),
            5.2,
        )

        stack = Group(meta, hero, seal, attr).arrange(DOWN, buff=0.22)
        stack.next_to(head, DOWN, buff=0.24)
        stack.set_x(0.0)
        if stack.get_bottom()[1] < -2.50:
            stack.to_edge(DOWN, buff=CAPTION_SAFE_BOTTOM_BUFF + 0.22)
        backdrop_glow.move_to(stack.get_center())

        return plate, head, [backdrop_glow, meta, hero, seal, attr]

    def construct(self):
        plate, head, (shell, meta, hero, seal, attr) = self.build()
        chunks = [shell, meta, hero, seal, attr]

        def _animate(scene, placed_head):
            kb_wait(scene, plate, "s02.doc")
            scene.play(
                pop_in(shell, shift=UP * 0.14),
                pop_in(meta, shift=UP * 0.10),
                pop_in(attr, shift=UP * 0.10),
                run_time=scene.dur("s02.doc", cap=0.8),
            )
            kb_wait(scene, plate, "s02.hero")
            hero.save_state()
            hero.scale(0.92)
            scene.play(
                pop_in(hero, shift=UP * 0.14),
                hero.animate.restore(),
                run_time=scene.dur("s02.hero", cap=1.4),
                rate_func=ease_out_cubic,
            )
            kb_wait(scene, plate, "s02.out")
            scene.play(
                pop_in(seal, shift=UP * 0.12),
                run_time=min(0.55, scene.dur("s02.out")),
            )
            lock_2d_hud(scene, plate, placed_head, shell, meta, hero, seal, attr)
            store_shot(scene, Group(plate, placed_head, *chunks))

        cine(self, plate, head, chunks, mode="custom", begin_cue="s02.plate", animate_fn=_animate)


class S03Pocket(ThreeDScene):
    def build(self):
        plate = delivery_driver_plate()
        q = big("بأي ثمن؟", size=96, color=CREAM)
        lab = fit(big("لو توصيل أغلى؟", size=54, color=C.GOLD_LIGHT), 5.6)
        copy_block = VGroup(q, lab).arrange(DOWN, buff=0.42, aligned_edge=RIGHT)
        copy_block.to_edge(LEFT, buff=SMPTE_SIDE_BUFF).to_edge(UP, buff=1.25)

        halo = glow((14, 4, 40), width=8.8, alpha=190)
        halo.move_to(copy_block.get_center())
        q_shadow = glow((9, 2, 30), width=8.4, alpha=215)
        q_shadow.scale_to_fit_height(3.8)
        q_shadow.move_to(q.get_center())
        return plate, None, [halo, q_shadow, q, lab]

    def construct(self):
        plate, head, (halo, q_shadow, q, lab) = self.build()
        chunks = [halo, q_shadow, q, lab]

        def _animate(scene, _placed_head):
            scene.add(halo, q_shadow)
            ensure_logo(scene)
            kb_wait(scene, plate, "s03.q")
            q_rt = scene.dur("s03.q", cap=1.4)
            scene.play(
                write_rtl(q[0], word_timestamps=cue_word_timestamps(scene, q[0], "s03.q", q_rt), total_duration=q_rt),
                plate.animate.scale(1.06).shift(RIGHT * 0.15),
                run_time=q_rt,
            )
            kb_wait(scene, plate, "s03.lab")
            scene.play(pop_in(lab, shift=UP * 0.22), run_time=scene.dur("s03.lab", cap=0.8))

        cine(
            self, plate, head, chunks, mode="custom",
            begin_cue="s03.plate", end_cue="s03.out", animate_fn=_animate, hud_mobs=chunks,
        )


class S04Dollar(ThreeDScene):
    def build(self):
        # Upgraded clean Iraqi dinar photograph with dark scrim + radial halo
        # guaranteeing WCAG 2.2 AA contrast (>= 4.5:1) on mobile screens.
        plate = bg(
            "iraqi_dinar_bundles_crop.jpg",
            darken=0.32,
            tint=0.22,
            scrims=(("left", 0.90, 0.65), ("bottom", 0.84, 0.48), ("top", 0.74, 0.40)),
        )
        price = fit(big("فلوسك", size=220, color=GOLD), 6.0)
        unit = big("على المحك", size=70, color=CREAM)
        hero_stack = VGroup(price, unit).arrange(DOWN, buff=0.28)
        hero_stack.to_edge(LEFT, buff=SMPTE_SIDE_BUFF)
        halo = glow((12, 2, 34), width=8.6, alpha=215)
        halo.move_to(hero_stack.get_center())
        return plate, None, [halo, price, unit]

    def construct(self):
        plate, head, (halo, price, unit) = self.build()
        chunks = [halo, price, unit]

        def _animate(scene, _placed_head):
            scene.add(halo)
            kb_wait(scene, plate, "s04.hero")
            price.save_state()
            price.scale(0.82)
            scene.play(
                pop_in(price),
                price.animate.restore(),
                plate.animate.scale(1.05),
                run_time=scene.dur("s04.hero", cap=1.0),
                rate_func=ease_out_cubic,
            )
            kb_wait(scene, plate, "s04.unit")
            scene.play(pop_in(unit, shift=UP * 0.2), run_time=scene.dur("s04.unit", cap=0.8))

        cine(
            self, plate, head, chunks, mode="custom",
            begin_cue="s04.plate", end_cue="s04.out", animate_fn=_animate, hud_mobs=chunks,
        )


GAUGES = {
    "iraq": dict(
        photo="ch11_14/baghdad_night.jpg",
        value=46.42,
        accent=C.GOLD_LIGHT,
        deep=C.BAD,
        light=C.CREAM,
        center=(0.35, -0.10),
        radius=1.68,
        name="العراق",
        name_size=38,
        num_size=108,
        halo_opacity=0.55,
        display="46.4",
        prefix="حوالي",
    ),
}


class S05Gtmi(ThreeDScene):
    """One Iraq GTMI 3D radial gauge centred over a real modern datacentre plate,
    strictly inside SMPTE safe bounds and above the bottom-15% mobile caption zone."""

    def build(self):
        plate = bg(
            "ch11_14/datacenter.jpg",
            darken=0.42,
            tint=0.28,
            scrims=(("top", 0.88, 0.48), ("bottom", 0.88, 0.48)),
        )
        head = headline("أقل من النصف", size=58)
        head.head_buff = SMPTE_TOP_BUFF

        context = fit(
            rtl_row(
                big("مؤشر", size=40, color=C.SKY_LIGHT),
                bignum("2025", size=44, color=C.SKY_LIGHT),
                big("من", size=40, color=SKY),
                bignum("100", size=42, color=SKY),
                buff=0.20,
            ),
            6.8,
        )
        context.to_edge(UP, buff=1.78)

        gauge_3d = radial_gauge_3d(
            0.4642,
            outer_radius=1.32,
            inner_radius=0.92,
            depth=0.30,
            color=GOLD,
            track_color=C.SURFACE_DEEP,
            center_label="46.4",
            subtitle="العراق",
            label_size=54,
            subtitle_size=38,
            tilt_deg=(12, -10),
        )
        frame_3d_safe(gauge_3d)
        gauge_3d.next_to(context, DOWN, buff=0.22)
        gauge_3d.set_x(0.0)
        if gauge_3d.get_bottom()[1] < -2.45:
            gauge_3d.to_edge(DOWN, buff=CAPTION_SAFE_BOTTOM_BUFF + 0.28)

        halo = glow((240, 180, 41), width=5.6, alpha=95)
        halo.move_to(gauge_3d.get_center())

        end_r = bignum("0", size=40, color=C.CREAM).next_to(gauge_3d, RIGHT, buff=0.45)
        end_l = bignum("100", size=40, color=C.CREAM).next_to(gauge_3d, LEFT, buff=0.45)
        ends = VGroup(end_r, end_l)

        return plate, head, dict(halo=halo, gauge=gauge_3d, ends=ends), context

    def construct(self):
        plate, head, g, context = self.build()
        chunks = [context, g["halo"], g["gauge"], g["ends"]]

        def _animate(scene, _placed_head):
            kb_wait(scene, plate, "s05.iraq.name")
            scene.play(
                pop_in(g["halo"]),
                pop_in(g["ends"]),
                run_time=min(0.6, scene.dur("s05.iraq.name")),
            )
            kb_wait(scene, plate, "s05.iraq.value")
            scene.play(
                pop_in(g["gauge"], shift=UP * 0.14),
                run_time=scene.dur("s05.iraq.value", cap=1.4),
                rate_func=ease_out_cubic,
            )

        cine(
            self, plate, head, chunks, mode="custom",
            begin_cue="s05.plate", end_cue="s05.out", animate_fn=_animate, hud_mobs=chunks,
        )


class S06Title(ThreeDScene):
    def build(self):
        plate = bg(
            "cuneiform.jpg",
            darken=0.38,
            tint=0.22,
            scrims=(("left", 0.92, 0.58), ("top", 0.86, 0.44), ("bottom", 0.88, 0.48)),
        )
        head = headline("«حيث بدأت الكتابة، تبدأ الدولة الرقمية»", size=50)
        head.head_buff = SMPTE_TOP_BUFF

        tag = big("بلا مصدر رسمي", size=42, color=CORAL)
        tag.to_edge(UP, buff=1.58)

        chip = emblem_medallion(
            "cpu-fill",
            color=TEAL,
            radius=1.18,
            fill=C.SURFACE_DEEP,
            icon_scale=1.12,
            stroke_width=5,
        )
        chip.next_to(tag, DOWN, buff=0.24).to_edge(LEFT, buff=2.15)
        chip_glow = glow((45, 212, 191), width=5.4, alpha=95)
        chip_glow.move_to(chip.get_center())

        now = big("رقاقة اليوم", size=54, color=CREAM)
        now.next_to(chip, DOWN, buff=0.24)
        clay = big("لوح طين", size=54, color=CREAM)
        clay.to_edge(RIGHT, buff=2.15).align_to(now, DOWN)

        return plate, head, [chip_glow, chip, clay, now, tag]

    def construct(self):
        plate, head, (chip_glow, chip, clay, now, tag) = self.build()
        chunks = [chip_glow, chip, clay, now, tag]

        def _animate(scene, _placed_head):
            kb_wait(scene, plate, "s06.clay")
            scene.play(
                pop_in(clay, shift=UP * 0.2),
                plate.animate.scale(1.05),
                run_time=scene.dur("s06.clay", cap=1.2),
            )
            kb_wait(scene, plate, "s06.now")
            scene.play(
                pop_in(chip_glow),
                pop_in(chip, shift=UP * 0.18),
                pop_in(now, shift=UP * 0.2),
                run_time=scene.dur("s06.now", cap=0.9),
            )
            kb_wait(scene, plate, "s06.tag")
            scene.play(pop_in(tag, shift=UP * 0.12), run_time=min(0.6, scene.dur("s06.tag")))

        cine(
            self, plate, head, chunks, mode="custom",
            begin_cue="s06.plate", end_cue="s06.out", animate_fn=_animate, hud_mobs=chunks,
        )


class S07NameShrink(ThreeDScene):
    def build(self):
        plate = bg(
            "ziggurat_first.jpg",
            darken=0.38,
            tint=0.30,
            scrims=(("top", 0.82, 0.48), ("bottom", 0.88, 0.50)),
        )
        keep = fit(big("وزارة الاقتصاد الرقمي والحوكمة", size=60, color=CREAM), 10.6)
        keep.to_edge(UP, buff=SMPTE_TOP_BUFF + 0.08)

        drop1 = big("والعلوم", size=58, color=CORAL)
        drop1.next_to(keep, DOWN, buff=0.38).to_edge(RIGHT, buff=1.65).rotate(-0.12)

        drop2 = big("والتكنولوجيا", size=58, color=C.CORAL_LIGHT)
        drop2.next_to(drop1, DOWN, buff=0.22).to_edge(LEFT, buff=1.65).rotate(0.10)

        q = big("ليش اختفى الباقي؟", size=60, color=GOLD)
        q.to_edge(DOWN, buff=CAPTION_SAFE_BOTTOM_BUFF + 0.22)
        return plate, None, [keep, drop1, drop2, q]

    def construct(self):
        plate, head, (keep, drop1, drop2, q) = self.build()
        chunks = [keep, drop1, drop2, q]

        def _animate(scene, _placed_head):
            kb_wait(scene, plate, "s07.keep")
            keep_rt = scene.dur("s07.keep", cap=1.2)
            scene.play(
                write_rtl(
                    keep[0],
                    word_timestamps=cue_word_timestamps(scene, keep[0], "s07.keep", keep_rt),
                    total_duration=keep_rt,
                ),
                run_time=keep_rt,
            )

            drop1.save_state()
            drop1.shift(UP * 2.6).rotate(0.35)
            kb_wait(scene, plate, "s07.drop1")
            scene.play(drop1.animate.restore(), run_time=scene.dur("s07.drop1", cap=1.1), rate_func=ease_out_cubic)

            drop2.save_state()
            drop2.shift(UP * 2.6).rotate(0.35)
            kb_wait(scene, plate, "s07.drop2")
            scene.play(drop2.animate.restore(), run_time=scene.dur("s07.drop2", cap=1.1), rate_func=ease_out_cubic)

            kb_wait(scene, plate, "s07.q")
            scene.play(
                pop_in(q, shift=UP * 0.2),
                plate.animate.scale(1.05),
                run_time=scene.dur("s07.q", cap=1.0),
            )

        cine(
            self, plate, head, chunks, mode="custom",
            begin_cue="s07.plate", end_cue="s07.out", animate_fn=_animate, hud_mobs=chunks,
        )


class S08PaperMaze(ThreeDScene):
    """Archive-drawer maze: glowing route winds right-to-left to the lit doorway."""

    def build(self):
        plate = bg(
            "ch08_10/archive_shelves.jpg",
            darken=0.40,
            tint=0.34,
            scrims=(("bottom", 0.84, 0.46), ("top", 0.84, 0.46), ("right", 0.68, 0.46)),
        )
        pts = [
            [5.30, -2.28, 0],
            [3.05, -2.02, 0],
            [3.05, -1.16, 0],
            [0.75, -0.94, 0],
            [0.75, -1.80, 0],
            [-1.45, -1.60, 0],
            [-1.45, -0.78, 0],
            [-3.85, -0.58, 0],
        ]
        path_pair = path_mob(pts, color=GOLD, width=8, glow_width=24)
        path_glow, main_path = path_pair[0], path_pair[1]
        spurs = VGroup()
        for spur_pts in (
            [[3.05, -1.16, 0], [4.45, -1.00, 0]],
            [[-1.45, -1.60, 0], [-2.85, -1.44, 0]],
        ):
            spur = VMobject(color=CORAL, stroke_width=6, stroke_opacity=0.85)
            spur.set_points_as_corners(spur_pts)
            spurs.add(spur, Dot(spur_pts[-1], radius=0.13, color=CORAL))
        path = VGroup(main_path, spurs)
        checks = VGroup(*[Dot(p, radius=0.12, color=CREAM) for p in pts[1:-1]])
        door = glow((255, 205, 110), width=4.2, alpha=170)
        door.move_to(pts[-1])

        citizen = big("المواطن", size=84, color=CREAM)
        maze = fit(big("متاهة معاملات", size=58, color=GOLD), 5.2)
        title_block = VGroup(citizen, maze).arrange(DOWN, buff=0.24)
        title_block.to_edge(RIGHT, buff=SMPTE_SIDE_BUFF).to_edge(UP, buff=SMPTE_TOP_BUFF + 0.06)
        return plate, None, [door, path_glow, path, checks, citizen, maze]

    def construct(self):
        plate, head, (door, path_glow, path, checks, citizen, maze) = self.build()
        chunks = [door, path_glow, path, checks, citizen, maze]

        def _animate(scene, _placed_head):
            kb_wait(scene, plate, "s08.citizen")
            cit_rt = scene.dur("s08.citizen", cap=1.0)
            scene.play(
                write_rtl(
                    citizen[0],
                    word_timestamps=cue_word_timestamps(scene, citizen[0], "s08.citizen", cit_rt),
                    total_duration=cit_rt,
                ),
                pop_in(maze, shift=UP * 0.2),
                plate.animate.scale(1.05).shift(LEFT * 0.15),
                run_time=cit_rt,
            )
            kb_wait(scene, plate, "s08.path")
            scene.play(
                Create(path_glow),
                Create(path[0]),
                pop_in(path[1]),
                run_time=scene.dur("s08.path", cap=2.6),
                rate_func=ease_out_cubic,
            )
            kb_wait(scene, plate, "s08.door")
            scene.play(pop_in(checks), pop_in(door), run_time=scene.dur("s08.door", cap=0.9))

        cine(
            self, plate, head, chunks, mode="custom",
            begin_cue="s08.plate", end_cue="s08.out", animate_fn=_animate, hud_mobs=chunks,
        )
