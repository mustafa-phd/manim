"""Chapter 1 (S01-S08) — real-media cinematic model, S05 gauges v6 (2D HUD via register_fixed_hud).

Word-cue animation: every visual element/movement is bound to a literal
spoken word from the script (see build/cues-ch01.md). The animated scene
(anim01_opening.Chapter01) provides scene.at(cue_key) / scene.dur(cue_key)
backed by ASR word timestamps when available, provisional times otherwise.
An element appears/completes exactly at its cue word: at() syncs to the
word start, dur() spans to the next cue word start (the word's own span).
Still renders show the settled state of the same constructions.
"""
import math

from manim import (
    DOWN,
    LEFT,
    RIGHT,
    UP,
    Create,
    Dot,
    Group,
    Prism,
    Scene,
    ValueTracker,
    VGroup,
    VMobject,
)
from manim.utils.rate_functions import ease_out_cubic

from components.badges import emblem_medallion
from components.shot_helpers import (
    CAPTION_SAFE_BOTTOM_BUFF,
    cine,
    cue_word_timestamps,
    kb_wait,
    lock_2d_hud,
    path_mob,
    shot_big as big,
    shot_bignum as bignum,
)
from pipeline.arabic_text import pop_in, write_rtl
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
    institutional_plaque_3d,
    num,
    rtl_row,
    store_shot,
)
from pipeline.realmedia import (
    bg,
    delivery_driver_plate,
    gauge_angle,
    gauge_dynamic,
    gauge_face_disc,
    gauge_static,
    glow,
    make_gauge_dynamic,
)
from pipeline.theme import C

CREAM = C.CREAM


class S01Hook(Scene):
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
            darken=0.58,
            tint=0.22,
            scrims=(("top", 0.84, 0.44), ("bottom", 0.88, 0.52)),
        )

        # Soft radial dark-indigo halo for crisp foreground separation
        halo = glow((12, 2, 34), width=13.4, alpha=165)
        halo.scale_to_fit_height(6.4)
        halo.center()

        # Thumbnail-continuity primary + secondary questions (relational stack, clear of logo)
        q = fit(big("تخلصك من الورق؟", size=74, color=CREAM), 9.4)
        sub_txt = fit(big("لو ترفع التوصيل؟", size=48, color=GOLD), 8.2)
        app_ic = deep_icon("mobile-screen-button", GOLD, height=0.50)
        sub = VGroup(sub_txt, app_ic).arrange(RIGHT, buff=0.22)
        copy_header = VGroup(q, sub).arrange(DOWN, buff=0.20, aligned_edge=RIGHT)
        copy_header.to_edge(UP, buff=0.44).to_edge(RIGHT, buff=1.15)

        # Ultra-simple single focal point: ONE centered 3D mobile plaque with
        # single crisp phone icon and flush metallic side rails (zero wireframe tower).
        mobile_plaque = institutional_plaque_3d(
            title="معاملة بالموبايل",
            subtitle=None,
            icon_name="phone-fill",
            width=6.8,
            height=1.85,
            depth=0.26,
            accent=TEAL,
            body_color=C.SURFACE,
            title_size=48,
            tilt_deg=(4, -6),
        )
        rail_l = Prism(
            dimensions=[0.06, 1.78, 0.28],
            fill_color=TEAL,
            fill_opacity=0.88,
            stroke_width=0,
        ).next_to(mobile_plaque, LEFT, buff=0.0)
        rail_r = Prism(
            dimensions=[0.06, 1.78, 0.28],
            fill_color=TEAL,
            fill_opacity=0.88,
            stroke_width=0,
        ).next_to(mobile_plaque, RIGHT, buff=0.0)
        focal = VGroup(mobile_plaque, rail_l, rail_r)
        frame_3d_safe(focal)
        focal.next_to(copy_header, DOWN, buff=0.34)
        focal.set_x(0.0)

        # Zeigarnik Open Loop — clean box-free typography over dark bottom scrim
        loop_txt = fit(big("منو يدفع… ومنو يستفيد؟", size=50, color=GOLD), 8.0)
        loop_ic = deep_icon("scale-balanced", GOLD, height=0.54)
        loop_badge = rtl_row(loop_ic, loop_txt, buff=0.26)
        loop_badge.to_edge(DOWN, buff=CAPTION_SAFE_BOTTOM_BUFF)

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


class S02NoLaw(Scene):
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
            darken=0.58,
            tint=0.28,
            scrims=(("top", 0.84, 0.42), ("bottom", 0.86, 0.46)),
        )
        head = headline("شنو سند الوزارة؟", size=58)
        head.head_buff = 0.36

        backdrop_glow = glow((12, 2, 34), width=11.5, alpha=190)
        backdrop_glow.scale_to_fit_height(5.2)
        backdrop_glow.center()

        meta = rtl_row(
            deep_icon("landmark", GOLD, height=0.46),
            big("قرار مجلس الوزراء", size=44, color=CREAM),
            buff=0.22,
        )
        hero = fit(
            rtl_row(
                big("قرار", size=88, color=CREAM),
                bignum("590", size=195, color=GOLD),
                buff=0.34,
                aligned_edge=DOWN,
            ),
            9.2,
        )
        seal = rtl_row(
            deep_icon("ban", CORAL, height=0.52),
            big("بلا قانون خاص", size=56, color=CORAL),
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

        stack = Group(meta, hero, seal, attr).arrange(DOWN, buff=0.30)
        stack.next_to(head, DOWN, buff=0.32)
        stack.set_x(0.0)
        if stack.get_bottom()[1] < -2.75:
            stack.to_edge(DOWN, buff=CAPTION_SAFE_BOTTOM_BUFF)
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


class S03Pocket(Scene):
    def build(self):
        plate = delivery_driver_plate()
        q = big("بأي ثمن؟", size=96, color=CREAM)
        lab = fit(big("لو توصيل أغلى؟", size=54, color=C.GOLD_LIGHT), 5.6)
        copy_block = VGroup(q, lab).arrange(DOWN, buff=0.45, aligned_edge=RIGHT)
        copy_block.to_edge(LEFT, buff=0.72).to_edge(UP, buff=1.35)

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


class S04Dollar(Scene):
    def build(self):
        # Real photograph of abundant Iraqi dinar banknotes with subtle left scrim
        # so the crisp Arabic typography pops with WCAG 2.2 AA contrast (>= 4.5:1).
        plate = bg(
            "iraqi_dinar_bundles_crop.jpg",
            darken=0.76,
            tint=0.14,
            scrims=(("left", 0.86, 0.56), ("bottom", 0.62, 0.40)),
        )
        price = fit(big("فلوسك", size=230, color=GOLD), 6.4)
        unit = big("على المحك", size=72, color=CREAM)
        hero_stack = VGroup(price, unit).arrange(DOWN, buff=0.30)
        hero_stack.to_edge(LEFT, buff=0.85)
        return plate, None, [price, unit]

    def construct(self):
        plate, head, (price, unit) = self.build()
        chunks = [price, unit]

        def _animate(scene, _placed_head):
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


class S05Gtmi(Scene):
    """One Iraq GTMI clean 2D gauge, hero centred over a real modern datacentre plate.
    0 right, 100 left; needle angle and lit sweep proportional to 46.42."""

    def build(self):
        plate = bg(
            "ch11_14/datacenter.jpg",
            darken=0.56,
            tint=0.28,
            scrims=(("top", 0.86, 0.48), ("bottom", 0.84, 0.44)),
        )
        gauges = {}
        for k, spec in GAUGES.items():
            r = spec["radius"]
            v = spec["value"]
            static = gauge_static(spec["center"], r, spec["accent"], spec["deep"], spec["light"])
            halo = glow(
                tuple(int(spec["accent"][i : i + 2], 16) for i in (1, 3, 5)),
                width=r * 2.7,
                alpha=90,
            )
            halo.set_opacity(spec.get("halo_opacity", 0.4))
            halo.move_to(static.get_center())
            disc = gauge_face_disc(spec["photo"], r * 1.58, spec["accent"])
            disc.move_to(static.get_center())
            dynamic = gauge_dynamic(spec["center"], r, v, spec["accent"], spec["deep"], spec["light"])

            if spec["name"] is None:
                name = Dot(radius=0.01).set_opacity(0)
            else:
                name = big(spec["name"], size=spec["name_size"], color=spec.get("name_color", spec["accent"]))
            number = big("؟", size=96, color=spec["accent"])
            readout = VGroup(number, name).arrange(DOWN, buff=0.10)
            readout.next_to(disc, DOWN, buff=0.14)
            if readout.get_bottom()[1] < -2.75:
                readout.to_edge(DOWN, buff=CAPTION_SAFE_BOTTOM_BUFF)

            ends = VGroup()
            for val in (0, 100):
                a = math.radians(gauge_angle(val))
                lab = num(str(val), size=38, color=C.CREAM)
                dist = r + (0.78 if r > 1.5 else 0.46)
                lab.move_to(static.get_center()).shift(RIGHT * (dist * math.cos(a)) + UP * (dist * math.sin(a)))
                ends.add(VGroup(lab))
            gauges[k] = dict(
                halo=halo,
                static=static,
                disc=disc,
                dynamic=dynamic,
                name=name,
                number=number,
                ends=ends,
            )
        head = headline("أقل من النصف", size=60)
        head.head_buff = 0.26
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
        context.to_edge(UP, buff=1.46)
        for g in gauges.values():
            for part in g.values():
                part.shift(DOWN * 0.20)
        return plate, head, gauges, context

    def construct(self):
        plate, head, gauges, context = self.build()
        chunks = [context]
        for g in gauges.values():
            chunks += [g["halo"], g["static"], g["disc"], g["dynamic"], g["ends"], g["name"], g["number"]]

        def _animate(scene, _placed_head):
            spec, g = GAUGES["iraq"], gauges["iraq"]
            kb_wait(scene, plate, "s05.iraq.name")
            scene.play(
                pop_in(g["halo"]),
                pop_in(g["static"]),
                pop_in(g["disc"]),
                pop_in(g["ends"]),
                run_time=min(0.6, scene.dur("s05.iraq.name")),
            )
            tracker = ValueTracker(0.0)
            dyn = make_gauge_dynamic(
                spec["center"],
                spec["radius"],
                tracker,
                spec["accent"],
                spec["deep"],
                spec["light"],
            )
            scene.add(dyn)
            kb_wait(scene, plate, "s05.iraq.value")
            scene.play(
                tracker.animate.set_value(spec["value"]),
                pop_in(g["number"], shift=UP * 0.12),
                pop_in(g["name"], shift=UP * 0.1),
                run_time=scene.dur("s05.iraq.value", cap=1.8),
                rate_func=ease_out_cubic,
            )
            dyn.clear_updaters()
            scene.remove(dyn)
            scene.add(g["dynamic"])
            chunks.append(dyn)

        cine(
            self, plate, head, chunks, mode="custom",
            begin_cue="s05.plate", end_cue="s05.out", animate_fn=_animate, hud_mobs=chunks,
        )


class S06Title(Scene):
    def build(self):
        plate = bg(
            "cuneiform.jpg",
            darken=0.62,
            tint=0.16,
            scrims=(("left", 0.92, 0.56), ("top", 0.80, 0.38), ("bottom", 0.84, 0.42)),
        )
        tag = big("بلا مصدر رسمي", size=42, color=CORAL)
        tag.to_edge(UP, buff=1.22)

        chip = emblem_medallion(
            "cpu-fill",
            color=TEAL,
            radius=1.48,
            fill=C.SURFACE_DEEP,
            icon_scale=1.15,
            stroke_width=5,
        )
        chip.next_to(tag, DOWN, buff=0.30).to_edge(LEFT, buff=1.85)
        chip_glow = glow((45, 212, 191), width=6.2, alpha=95)
        chip_glow.move_to(chip.get_center())

        now = big("رقاقة اليوم", size=58, color=CREAM)
        now.next_to(chip, DOWN, buff=0.32)
        clay = big("لوح طين", size=58, color=CREAM)
        clay.to_edge(RIGHT, buff=1.95).align_to(now, DOWN)

        head = headline("«حيث بدأت الكتابة، تبدأ الدولة الرقمية»", size=54)
        head.head_buff = 0.36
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


class S07NameShrink(Scene):
    def build(self):
        plate = bg(
            "ziggurat_first.jpg",
            darken=0.72,
            tint=0.28,
            scrims=(("top", 0.72, 0.45), ("bottom", 0.82, 0.45)),
        )
        keep = fit(big("وزارة الاقتصاد الرقمي والحوكمة", size=64, color=CREAM), 12.4)
        keep.to_edge(UP, buff=1.08)

        drop1 = big("والعلوم", size=60, color=CORAL)
        drop1.next_to(keep, DOWN, buff=0.45).to_edge(RIGHT, buff=1.45).rotate(-0.15)

        drop2 = big("والتكنولوجيا", size=60, color=C.CORAL_LIGHT)
        drop2.next_to(drop1, DOWN, buff=0.28).to_edge(LEFT, buff=1.15).rotate(0.13)

        q = big("ليش اختفى الباقي؟", size=64, color=GOLD)
        q.to_edge(DOWN, buff=CAPTION_SAFE_BOTTOM_BUFF)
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


class S08PaperMaze(Scene):
    """Archive-drawer maze: glowing route winds right-to-left to the lit doorway."""

    def build(self):
        plate = bg(
            "ch08_10/archive_shelves.jpg",
            darken=0.52,
            tint=0.34,
            scrims=(("bottom", 0.78, 0.42), ("top", 0.82, 0.46), ("right", 0.6, 0.42)),
        )
        pts = [
            [5.95, -2.65, 0],
            [3.35, -2.38, 0],
            [3.35, -1.42, 0],
            [0.85, -1.20, 0],
            [0.85, -2.14, 0],
            [-1.55, -1.92, 0],
            [-1.55, -1.00, 0],
            [-4.05, -0.78, 0],
        ]
        path_pair = path_mob(pts, color=GOLD, width=8, glow_width=24)
        path_glow, main_path = path_pair[0], path_pair[1]
        spurs = VGroup()
        for spur_pts in (
            [[3.35, -1.42, 0], [4.85, -1.25, 0]],
            [[-1.55, -1.92, 0], [-3.05, -1.75, 0]],
        ):
            spur = VMobject(color=CORAL, stroke_width=6, stroke_opacity=0.85)
            spur.set_points_as_corners(spur_pts)
            spurs.add(spur, Dot(spur_pts[-1], radius=0.13, color=CORAL))
        path = VGroup(main_path, spurs)
        checks = VGroup(*[Dot(p, radius=0.12, color=CREAM) for p in pts[1:-1]])
        door = glow((255, 205, 110), width=4.2, alpha=170)
        door.move_to(pts[-1])

        citizen = big("المواطن", size=88, color=CREAM)
        maze = fit(big("متاهة معاملات", size=60, color=GOLD), 5.4)
        title_block = VGroup(citizen, maze).arrange(DOWN, buff=0.26)
        title_block.to_edge(RIGHT, buff=0.95).to_edge(UP, buff=0.95)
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
