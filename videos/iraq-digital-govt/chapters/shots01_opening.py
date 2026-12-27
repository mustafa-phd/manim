"""Chapter 1 (S01-S08) — real-media cinematic model, S05 gauges v6.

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
    Circle,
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

from components.shot_helpers import (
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
    HEADLINE_MAX_WIDTH,
    SKY,
    TEAL,
    crossfade_plate,
    decree_card,
    deep_icon,
    ensure_logo,
    fit,
    frame_3d_safe,
    header,
    headline,
    institutional_plaque_3d,
    num,
    pill,
    rtl_row,
    status_chip,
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
# Canonical HUD locking via `lock_2d_hud` (delegates to `scene.register_fixed_hud`)
# keeps 2D background plates and Arabic HUD text flat during 3D camera pushes.
CAPTION_SAFE_BOTTOM_BUFF = 1.25  # Clears YouTube's bottom 15% caption zone (y >= -2.8)


def _head(head):
    if head is None:
        head = Dot(radius=0.01).set_opacity(0)
    if head.width > HEADLINE_MAX_WIDTH:
        head.scale_to_fit_width(HEADLINE_MAX_WIDTH)
    head.to_edge(UP, buff=getattr(head, "head_buff", 0.42))
    head.align_to(Dot([5.69, 0, 0]), RIGHT)
    return head


def _still(scene, plate, head, chunks):
    scene.camera.background_color = C.BG
    scene.add(plate, *chunks, _head(head), header())


def _active_plate(scene, fallback_plate):
    prev = getattr(scene, "_prev_shot_group", None)
    if prev is not None and getattr(prev, "submobjects", None):
        return prev.submobjects[0]
    return fallback_plate


def _begin(scene, plate, head, cue):
    """Animated entry: persistent logo frontmost; continuous ambient Ken Burns drift
    until the cue word, then direct plate-to-plate crossfade."""
    scene.camera.background_color = C.BG
    ensure_logo(scene)
    kb_wait(scene, _active_plate(scene, plate), cue)
    crossfade_plate(scene, plate, run_time=min(0.6, scene.dur(cue)))
    head = _head(head)
    if head.width > 0.1:
        rt = min(0.7, scene.dur(cue, cap=0.7))
        ts = cue_word_timestamps(scene, head, cue, rt)
        scene.play(write_rtl(head, word_timestamps=ts, total_duration=rt), run_time=rt)
    lock_2d_hud(scene, plate, head)
    return head


def _end(scene, plate, head, chunks, cue, hud_mobs=None):
    # No fade to empty indigo: the settled shot stays alive with gentle ambient
    # Ken Burns plate motion until the next shot crossfades straight over it.
    lock_2d_hud(scene, plate, head, *(hud_mobs or ()))
    kb_wait(scene, plate, cue)
    store_shot(scene, Group(plate, head, *chunks))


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
        sub_txt = fit(big("لو رسوم التطبيقات ترفع التوصيل؟", size=46, color=GOLD), 8.8)
        app_ic = deep_icon("mobile-screen-button", GOLD, height=0.50)
        sub = VGroup(sub_txt, app_ic).arrange(RIGHT, buff=0.22)
        copy_header = VGroup(q, sub).arrange(DOWN, buff=0.20, aligned_edge=RIGHT)
        copy_header.to_edge(UP, buff=0.44).to_edge(RIGHT, buff=1.15)

        # Ultra-simple single focal point: ONE centered 3D mobile plaque with
        # single crisp phone icon and flush metallic side rails (zero wireframe tower).
        mobile_plaque = institutional_plaque_3d(
            title="معاملة بالموبايل",
            subtitle="بلا ورق ومراجعات",
            icon_name="phone-fill",
            width=7.4,
            height=2.15,
            depth=0.26,
            accent=TEAL,
            body_color=C.SURFACE,
            title_size=46,
            subtitle_size=40,
            tilt_deg=(4, -6),
        )
        rail_l = Prism(
            dimensions=[0.06, 2.08, 0.28],
            fill_color=TEAL,
            fill_opacity=0.88,
            stroke_width=0,
        ).next_to(mobile_plaque, LEFT, buff=0.0)
        rail_r = Prism(
            dimensions=[0.06, 2.08, 0.28],
            fill_color=TEAL,
            fill_opacity=0.88,
            stroke_width=0,
        ).next_to(mobile_plaque, RIGHT, buff=0.0)
        focal = VGroup(mobile_plaque, rail_l, rail_r)
        frame_3d_safe(focal)
        focal.next_to(copy_header, DOWN, buff=0.26)
        focal.set_x(0.0)

        # Zeigarnik Open Loop pill (clear of YouTube's bottom 15% caption zone)
        loop_txt = fit(big("منو يدفع… ومنو يستفيد؟", size=46, color=GOLD), 7.6)
        loop_ic = deep_icon("scale-balanced", GOLD, height=0.50)
        loop_row = rtl_row(loop_ic, loop_txt, buff=0.26)
        loop_badge = pill(
            loop_row,
            GOLD,
            pad_x=0.68,
            pad_y=0.28,
            fill=C.BG,
            opacity=0.92,
            stroke_width=3.0,
        )
        loop_badge.to_edge(DOWN, buff=CAPTION_SAFE_BOTTOM_BUFF)

        return plate, None, [halo, q, sub, focal, loop_badge]

    def construct(self):
        plate, head, (halo, q, sub, focal, loop_badge) = self.build()
        chunks = [halo, q, sub, focal, loop_badge]
        if not getattr(self, "animate_mode", False):
            return _still(self, plate, head, chunks)

        # Frame-1 immediate kinetic motion + SFX cue (zero initial wait() stall)
        self.camera.background_color = C.BG
        ensure_logo(self)
        if hasattr(self, "cue_sound"):
            self.cue_sound("hero_pop", label="S01Hook.frame1_impact", at=0.0)

        head = _head(head)
        self.add(plate, halo)
        ensure_logo(self)
        lock_2d_hud(self, plate, halo, head)

        cue_times = getattr(self, "cue_times", {})

        # Immediate Frame-1 kinetic launch: plate push-in + headline + single focal plaque
        frame1_rt = self.dur("s01.plate", cap=0.55) if "s01.plate" in cue_times else 0.85
        q_ts = cue_word_timestamps(self, q[0], "s01.plate", frame1_rt)
        self.play(
            write_rtl(q[0], word_timestamps=q_ts, total_duration=frame1_rt),
            pop_in(focal, shift=UP * 0.20),
            plate.animate.scale(1.04).shift(LEFT * 0.10),
            run_time=frame1_rt,
            rate_func=ease_out_cubic,
        )
        lock_2d_hud(self, q)

        # Opening 60s entity cue visual handlers (عراق باس / الحوسبة السحابية / كوكل كلاود)
        entity_specs = (
            ("s01.iraq_pass", "عراق باس", TEAL, "phone-fill"),
            ("s01.cloud", "الحوسبة السحابية", SKY, "cloud"),
            ("s01.google_cloud", "كوكل كلاود", GOLD, "server"),
        )
        entity_chips = [
            status_chip(
                lbl,
                accent=col,
                icon_name=ic,
                fill=C.SURFACE_DEEP,
                size=38,
                pad_x=0.30,
                pad_y=0.14,
                max_width=3.6,
            )
            for _ck, lbl, col, ic in entity_specs
        ]
        entity_row = Group(*reversed(entity_chips)).arrange(RIGHT, buff=0.24)
        entity_row.next_to(focal, DOWN, buff=0.22)
        entity_by_cue = {
            spec[0]: chip for spec, chip in zip(entity_specs, entity_chips)
        }

        if "s01.iraq_pass" in cue_times:
            kb_wait(self, plate, "s01.iraq_pass")
            rt = self.dur("s01.iraq_pass", cap=0.52)
            chip = entity_by_cue["s01.iraq_pass"]
            self.play(pop_in(chip, shift=UP * 0.14), run_time=rt, rate_func=ease_out_cubic)
            lock_2d_hud(self, chip)
            chunks.append(chip)

        # Focal emphasis beat
        if "s01.q" in cue_times:
            kb_wait(self, plate, "s01.q")
            q_rt = self.dur("s01.q", cap=0.62)
        else:
            q_rt = 0.65
        self.play(
            focal.animate.scale(1.03),
            plate.animate.scale(1.015),
            run_time=q_rt,
            rate_func=ease_out_cubic,
        )

        for ck in ("s01.cloud", "s01.google_cloud"):
            if ck in cue_times:
                kb_wait(self, plate, ck)
                rt = self.dur(ck, cap=0.38)
                chip = entity_by_cue[ck]
                self.play(pop_in(chip, shift=UP * 0.14), run_time=rt, rate_func=ease_out_cubic)
                lock_2d_hud(self, chip)
                chunks.append(chip)

        # Secondary thumbnail-continuity stakes beat
        if "s01.sub" in cue_times:
            kb_wait(self, plate, "s01.sub")
            sub_rt = self.dur("s01.sub", cap=1.0)
        else:
            sub_rt = 0.85
        self.play(
            pop_in(sub, shift=UP * 0.18),
            run_time=sub_rt,
            rate_func=ease_out_cubic,
        )
        lock_2d_hud(self, sub)

        # Zeigarnik Open Loop surfaced well within the first 20s
        if "s01.loop" in cue_times:
            kb_wait(self, plate, "s01.loop")
            loop_rt = self.dur("s01.loop", cap=0.95)
        else:
            loop_rt = 0.80
        if hasattr(self, "cue_sound"):
            self.cue_sound("alert", label="S01Hook.zeigarnik_open_loop")
        self.play(
            pop_in(loop_badge, shift=UP * 0.16),
            plate.animate.shift(LEFT * 0.05),
            run_time=loop_rt,
            rate_func=ease_out_cubic,
        )
        lock_2d_hud(self, loop_badge)

        _end(self, plate, head, chunks, "s01.out")


class S02NoLaw(Scene):
    """Institutional architectural decree hero for Decision 590 («قرار 590 — بلا قانون خاص»).

    Built on shared components (`decree_card`, `status_chip`): full-bleed real
    office-documents photograph (`paper.jpg`) with subtle dark scrim for WCAG 2.2 AA
    contrast, elevated dark-indigo glass institutional decree card with duotone legal
    emblems, razor-sharp gold 590 hero, and WCAG 2.2 AA verified double-bordered seal.
    """

    def build(self):
        plate = bg(
            "paper.jpg",
            darken=0.58,
            tint=0.22,
            scrims=(("top", 0.82, 0.38), ("bottom", 0.84, 0.42)),
        )
        head = headline("شنو سند الوزارة؟", size=60)
        head.head_buff = 0.34

        decree = decree_card(
            kicker="قرار مجلس الوزراء",
            kicker_icon="landmark",
            hero_prefix="قرار",
            hero_number="590",
            hero_emblem="scale-balanced",
            secondary_prefix="مع قرار نيابي",
            secondary_number="76",
            seal_text=None,
            accent=GOLD,
            seal_accent=CORAL,
            width=HEADLINE_MAX_WIDTH,
            fill=C.SHADOW,
            opacity=0.88,
        )
        decree["card"].to_edge(UP, buff=1.22)
        decree["hero"].next_to(decree["meta"], DOWN, buff=0.22)

        seal = status_chip(
            "بلا قانون خاص",
            accent=CORAL,
            icon_name="ban",
            fill=C.CRIMSON_DARK,
            size=38,
            pad_x=0.52,
            pad_y=0.18,
            max_width=6.4,
        )
        seal.next_to(decree["hero"], DOWN, buff=0.22)

        attr = status_chip(
            "حسب بيان وزيرها",
            accent=GOLD,
            icon_name="file-earmark-text-fill",
            fill=C.BG,
            size=38,
            pad_x=0.38,
            pad_y=0.14,
            max_width=5.2,
        )
        attr.next_to(decree["card"], DOWN, buff=0.22)
        if attr.get_bottom()[1] < -2.75:
            attr.to_edge(DOWN, buff=CAPTION_SAFE_BOTTOM_BUFF)

        return plate, head, [decree["shell"], decree["meta"], decree["hero"], seal, attr]

    def construct(self):
        plate, head, (shell, meta, hero, seal, attr) = self.build()
        chunks = [shell, meta, hero, seal, attr]
        if not getattr(self, "animate_mode", False):
            return _still(self, plate, head, chunks)
        head = _begin(self, plate, head, "s02.plate")
        kb_wait(self, plate, "s02.doc")
        self.play(
            pop_in(shell, shift=UP * 0.14),
            pop_in(meta, shift=UP * 0.10),
            pop_in(attr, shift=UP * 0.10),
            run_time=self.dur("s02.doc", cap=0.8),
        )
        kb_wait(self, plate, "s02.hero")
        hero.save_state()
        hero.scale(0.92)
        self.play(
            pop_in(hero, shift=UP * 0.14),
            hero.animate.restore(),
            run_time=self.dur("s02.hero", cap=1.4),
            rate_func=ease_out_cubic,
        )
        kb_wait(self, plate, "s02.out")
        self.play(
            pop_in(seal, shift=UP * 0.12),
            run_time=min(0.55, self.dur("s02.out")),
        )
        lock_2d_hud(self, plate, head, shell, meta, hero, seal, attr)
        store_shot(self, Group(plate, head, *chunks))


class S03Pocket(Scene):
    def build(self):
        plate = delivery_driver_plate()
        q = big("بأي ثمن؟", size=96, color=CREAM)
        lab = fit(big("خدمات… لو توصيل أغلى؟", size=52, color=C.GOLD_LIGHT), 5.6)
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
        if not getattr(self, "animate_mode", False):
            return _still(self, plate, head, [halo, q_shadow, q, lab])
        head = _begin(self, plate, head, "s03.plate")
        self.add(halo, q_shadow)
        ensure_logo(self)
        kb_wait(self, plate, "s03.q")
        q_rt = self.dur("s03.q", cap=1.4)
        self.play(
            write_rtl(q[0], word_timestamps=cue_word_timestamps(self, q[0], "s03.q", q_rt), total_duration=q_rt),
            plate.animate.scale(1.06).shift(RIGHT * 0.15),
            run_time=q_rt,
        )
        kb_wait(self, plate, "s03.lab")
        self.play(pop_in(lab, shift=UP * 0.22), run_time=self.dur("s03.lab", cap=0.8))
        _end(self, plate, head, [halo, q_shadow, q, lab], "s03.out", hud_mobs=[halo, q_shadow, q, lab])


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
        if not getattr(self, "animate_mode", False):
            return _still(self, plate, head, [price, unit])
        head = _begin(self, plate, head, "s04.plate")
        kb_wait(self, plate, "s04.hero")
        price.save_state()
        price.scale(0.82)
        self.play(
            pop_in(price),
            price.animate.restore(),
            plate.animate.scale(1.05),
            run_time=self.dur("s04.hero", cap=1.0),
            rate_func=ease_out_cubic,
        )
        kb_wait(self, plate, "s04.unit")
        self.play(pop_in(unit, shift=UP * 0.2), run_time=self.dur("s04.unit", cap=0.8))
        _end(self, plate, head, [price, unit], "s04.out", hud_mobs=[price, unit])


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


def gauge_group(spec, value=None):
    """Settled clean 2D gauge: halo, static track/ticks, real-photo dial disc,
    dynamic arc/needle, and relationally placed name and value."""
    r = spec["radius"]
    v = spec["value"] if value is None else value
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
    return dict(
        halo=halo,
        static=static,
        disc=disc,
        dynamic=dynamic,
        name=name,
        number=number,
        ends=ends,
    )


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
        gauges = {k: gauge_group(spec) for k, spec in GAUGES.items()}
        head = headline("أقل من النصف", size=60)
        head.head_buff = 0.26
        context = fit(
            rtl_row(
                big("الحكومة الرقمية", size=38, color=C.SKY_LIGHT),
                bignum("2025", size=42, color=C.SKY_LIGHT),
                big("— الدرجة من", size=38, color=SKY),
                bignum("100", size=38, color=SKY),
                buff=0.22,
            ),
            8.4,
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
        if not getattr(self, "animate_mode", False):
            return _still(self, plate, head, chunks)
        head = _begin(self, plate, head, "s05.plate")
        spec, g = GAUGES["iraq"], gauges["iraq"]
        kb_wait(self, plate, "s05.iraq.name")
        self.play(
            pop_in(g["halo"]),
            pop_in(g["static"]),
            pop_in(g["disc"]),
            pop_in(g["ends"]),
            run_time=min(0.6, self.dur("s05.iraq.name")),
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
        self.add(dyn)
        kb_wait(self, plate, "s05.iraq.value")
        self.play(
            tracker.animate.set_value(spec["value"]),
            pop_in(g["number"], shift=UP * 0.12),
            pop_in(g["name"], shift=UP * 0.1),
            run_time=self.dur("s05.iraq.value", cap=1.8),
            rate_func=ease_out_cubic,
        )
        dyn.clear_updaters()
        self.remove(dyn)
        self.add(g["dynamic"])
        chunks.append(dyn)
        _end(self, plate, head, chunks, "s05.out", hud_mobs=chunks)


def _chip_emblem(radius=1.72):
    """Clean single duotone microchip medallion (replaces 185 lines of raw PIL boilerplate)."""
    ring = Circle(
        radius=radius,
        fill_color=C.SURFACE_DEEP,
        fill_opacity=0.92,
        stroke_color=TEAL,
        stroke_width=5,
    )
    ic = deep_icon("cpu-fill", TEAL, height=radius * 1.15)
    ic.move_to(ring.get_center())
    return VGroup(ring, ic)


class S06Title(Scene):
    def build(self):
        plate = bg(
            "cuneiform.jpg",
            darken=0.62,
            tint=0.16,
            scrims=(("left", 0.92, 0.56), ("top", 0.80, 0.38), ("bottom", 0.84, 0.42)),
        )
        tag_text = big("عبارة منقولة بلا مصدر رسمي منشور", size=38, color=C.GOLD_LIGHT)
        tag = pill(
            tag_text,
            CORAL,
            pad_x=0.68,
            pad_y=0.20,
            fill=C.SURFACE_DEEP,
            opacity=0.92,
            stroke_width=3,
        )
        tag.to_edge(UP, buff=1.18)

        chip = _chip_emblem(radius=1.48)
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
        if not getattr(self, "animate_mode", False):
            return _still(self, plate, head, chunks)
        head = _begin(self, plate, head, "s06.plate")
        kb_wait(self, plate, "s06.clay")
        self.play(
            pop_in(clay, shift=UP * 0.2),
            plate.animate.scale(1.05),
            run_time=self.dur("s06.clay", cap=1.2),
        )
        kb_wait(self, plate, "s06.now")
        self.play(
            pop_in(chip_glow),
            pop_in(chip, shift=UP * 0.18),
            pop_in(now, shift=UP * 0.2),
            run_time=self.dur("s06.now", cap=0.9),
        )
        kb_wait(self, plate, "s06.tag")
        self.play(pop_in(tag, shift=UP * 0.12), run_time=min(0.6, self.dur("s06.tag")))
        _end(self, plate, head, chunks, "s06.out", hud_mobs=chunks)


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
        if not getattr(self, "animate_mode", False):
            return _still(self, plate, head, [keep, drop1, drop2, q])
        head = _begin(self, plate, head, "s07.plate")
        kb_wait(self, plate, "s07.keep")
        keep_rt = self.dur("s07.keep", cap=1.2)
        self.play(
            write_rtl(
                keep[0],
                word_timestamps=cue_word_timestamps(self, keep[0], "s07.keep", keep_rt),
                total_duration=keep_rt,
            ),
            run_time=keep_rt,
        )

        drop1.save_state()
        drop1.shift(UP * 2.6).rotate(0.35)
        kb_wait(self, plate, "s07.drop1")
        self.play(drop1.animate.restore(), run_time=self.dur("s07.drop1", cap=1.1), rate_func=ease_out_cubic)

        drop2.save_state()
        drop2.shift(UP * 2.6).rotate(0.35)
        kb_wait(self, plate, "s07.drop2")
        self.play(drop2.animate.restore(), run_time=self.dur("s07.drop2", cap=1.1), rate_func=ease_out_cubic)

        kb_wait(self, plate, "s07.q")
        self.play(
            pop_in(q, shift=UP * 0.2),
            plate.animate.scale(1.05),
            run_time=self.dur("s07.q", cap=1.0),
        )
        _end(self, plate, head, [keep, drop1, drop2, q], "s07.out", hud_mobs=[keep, drop1, drop2, q])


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
        if not getattr(self, "animate_mode", False):
            return _still(self, plate, head, chunks)
        head = _begin(self, plate, head, "s08.plate")
        kb_wait(self, plate, "s08.citizen")
        cit_rt = self.dur("s08.citizen", cap=1.0)
        self.play(
            write_rtl(
                citizen[0],
                word_timestamps=cue_word_timestamps(self, citizen[0], "s08.citizen", cit_rt),
                total_duration=cit_rt,
            ),
            pop_in(maze, shift=UP * 0.2),
            plate.animate.scale(1.05).shift(LEFT * 0.15),
            run_time=cit_rt,
        )
        kb_wait(self, plate, "s08.path")
        self.play(
            Create(path_glow),
            Create(path[0]),
            pop_in(path[1]),
            run_time=self.dur("s08.path", cap=2.6),
            rate_func=ease_out_cubic,
        )
        kb_wait(self, plate, "s08.door")
        self.play(pop_in(checks), pop_in(door), run_time=self.dur("s08.door", cap=0.9))
        _end(self, plate, head, chunks, "s08.out", hud_mobs=chunks)
