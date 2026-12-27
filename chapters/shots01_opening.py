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
    FadeIn,
    Group,
    Scene,
    ValueTracker,
    VGroup,
    VMobject,
)
from manim.utils.rate_functions import ease_out_cubic

from pipeline.arabic_text import pop_in, write_rtl
from pipeline.common import (
    CORAL,
    GOLD,
    HEADLINE_MAX_WIDTH,
    SKY,
    TEAL,
    building_tower_3d,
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
from components.shot_helpers import path_mob, shot_big as big, shot_bignum as bignum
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


def _head(head):
    if head is None:
        head = Dot(radius=0.01).set_opacity(0)
    if head.width > HEADLINE_MAX_WIDTH:
        head.scale_to_fit_width(HEADLINE_MAX_WIDTH)
    head.to_edge(UP, buff=getattr(head, "head_buff", 0.42))
    head.shift(RIGHT * 0.55)
    return head


def _still(scene, plate, head, chunks):
    scene.camera.background_color = C.BG
    scene.add(plate, *chunks, _head(head), header())


def _begin(scene, plate, head, cue):
    """Animated entry: persistent logo frontmost; the plate
    crossfades directly from the previous shot at its cue word."""
    scene.camera.background_color = C.BG
    ensure_logo(scene)
    scene.at(cue)
    crossfade_plate(scene, plate, run_time=min(0.6, scene.dur(cue)))
    head = _head(head)
    if head.width > 0.1:
        scene.play(write_rtl(head), run_time=0.7)
    return head


def _end(scene, plate, head, chunks, cue):
    # No fade to empty indigo: the settled shot stays until the next
    # shot's plate crossfades straight over it.
    scene.at(cue)
    store_shot(scene, Group(plate, head, *chunks))


class S01Hook(Scene):
    """0-20s Extreme Hook with thumbnail continuity (digital mobile transaction vs
    paper bureaucracy stakes), Frame-1 immediate kinetic motion + SFX, true 3D
    components (`components.three_d`), bundled `icons/`, and Zeigarnik Open Loop.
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

        # Thumbnail-continuity primary question (clear of persistent top-left logo)
        q = fit(big("تخلصك من الورق؟", size=74, color=CREAM), 9.4)
        q.to_edge(UP, buff=0.52).shift(RIGHT * 0.55)

        # Secondary stakes question (matches thumbnail_gen.py secondary + script)
        sub_txt = fit(big("لو رسوم التطبيقات ترفع التوصيل؟", size=46, color=GOLD), 8.8)
        app_ic = deep_icon("mobile-screen-button", GOLD, height=0.50)
        sub = VGroup(sub_txt, app_ic).arrange(RIGHT, buff=0.22)
        sub.next_to(q, DOWN, buff=0.22)
        sub.align_to(q, RIGHT).shift(LEFT * 0.15)

        # Clean simplified 3D visual stakes: Digital mobile card (right / RTL start)
        # vs single-tier document pedestal with one crisp icon (NO 5-floor pyramid stack).
        mobile_plaque = institutional_plaque_3d(
            title="معاملة بالموبايل",
            subtitle="بلا ورق ومراجعات",
            icon_name="phone-fill",
            width=4.55,
            height=2.15,
            depth=0.28,
            accent=TEAL,
            body_color=C.SURFACE,
            title_size=42,
            subtitle_size=38,
            tilt_deg=(6, -8),
        )
        frame_3d_safe(mobile_plaque)

        paper_tower = building_tower_3d(
            label="أوراق ومراجعات",
            floors=1,
            width=2.15,
            depth=0.72,
            floor_height=0.82,
            accent=CORAL,
            body_color=C.SURFACE,
            icon_name="file-earmark-text-fill",
            label_size=38,
            tilt_deg=(6, 8),
        )
        frame_3d_safe(paper_tower)
        if paper_tower.height > 2.35:
            paper_tower.scale_to_fit_height(2.35)

        # Single crisp duotone contrast icon centered relationally between both stakes
        rule = deep_icon("arrow-left-right", GOLD, height=0.70)
        stakes_row = VGroup(paper_tower, rule, mobile_plaque).arrange(RIGHT, buff=1.15)
        stakes_row.next_to(sub, DOWN, buff=0.52)

        # Zeigarnik Open Loop pill (unified badge builder, zero raw RoundedRectangle)
        loop_txt = fit(big("منو يدفع… ومنو يستفيد؟", size=46, color=GOLD), 7.6)
        loop_ic = deep_icon("scale-balanced", GOLD, height=0.50)
        loop_row = rtl_row(loop_ic, loop_txt, buff=0.26)
        loop_badge = pill(
            loop_row,
            GOLD,
            pad_x=0.72,
            pad_y=0.34,
            fill=C.BG,
            opacity=0.92,
            stroke_width=3.0,
        )
        loop_badge.to_edge(DOWN, buff=0.48)

        return plate, None, [halo, q, sub, mobile_plaque, rule, paper_tower, loop_badge]

    def construct(self):
        plate, head, (halo, q, sub, mobile_plaque, rule, paper_tower, loop_badge) = self.build()
        chunks = [halo, q, sub, mobile_plaque, rule, paper_tower, loop_badge]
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

        # Immediate Frame-1 kinetic launch: plate push-in + headline + 3D stakes
        frame1_rt = self.dur("s01.plate", cap=1.15) if "s01.plate" in getattr(self, "cue_times", {}) else 1.0
        self.play(
            write_rtl(q[0]),
            pop_in(mobile_plaque, shift=LEFT * 0.24),
            pop_in(paper_tower, shift=RIGHT * 0.24),
            plate.animate.scale(1.045).shift(LEFT * 0.12),
            run_time=frame1_rt,
            rate_func=ease_out_cubic,
        )

        # Contrast divider beat
        if "s01.q" in getattr(self, "cue_times", {}):
            self.at("s01.q")
            q_rt = self.dur("s01.q", cap=1.35)
        else:
            q_rt = 0.85
        self.play(
            pop_in(rule, shift=UP * 0.12),
            plate.animate.scale(1.02),
            run_time=q_rt,
            rate_func=ease_out_cubic,
        )

        # Secondary thumbnail-continuity stakes beat
        if "s01.sub" in getattr(self, "cue_times", {}):
            self.at("s01.sub")
            sub_rt = self.dur("s01.sub", cap=1.0)
        else:
            sub_rt = 0.85
        self.play(
            pop_in(sub, shift=UP * 0.18),
            run_time=sub_rt,
            rate_func=ease_out_cubic,
        )

        # Zeigarnik Open Loop surfaced well within the first 20s
        if "s01.loop" in getattr(self, "cue_times", {}):
            self.at("s01.loop")
            loop_rt = self.dur("s01.loop", cap=0.95)
        else:
            loop_rt = 0.80
        if hasattr(self, "cue_sound"):
            self.cue_sound("alert", label="S01Hook.zeigarnik_open_loop")
        self.play(
            pop_in(loop_badge, shift=UP * 0.16),
            plate.animate.shift(LEFT * 0.06),
            run_time=loop_rt,
            rate_func=ease_out_cubic,
        )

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
        decree["card"].center().shift(RIGHT * 0.20 + UP * 0.02)
        decree["hero"].shift(UP * 0.65)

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
        seal.next_to(decree["hero"], DOWN, buff=0.28)

        attr = status_chip(
            "حسب بيان وزيرها",
            accent=GOLD,
            icon_name="file-earmark-text-fill",
            fill=C.BG,
            size=28,
            pad_x=0.38,
            pad_y=0.14,
            max_width=4.4,
        )
        attr.next_to(decree["card"], DOWN, buff=0.28)
        attr.align_to(decree["card"], LEFT).shift(RIGHT * ((decree["card"].width - attr.width) / 2))

        return plate, head, [decree["shell"], decree["meta"], decree["hero"], seal, attr]

    def construct(self):
        plate, head, (shell, meta, hero, seal, attr) = self.build()
        chunks = [shell, meta, hero, seal, attr]
        if not getattr(self, "animate_mode", False):
            return _still(self, plate, head, chunks)
        head = _begin(self, plate, head, "s02.plate")
        self.at("s02.doc")
        self.play(
            pop_in(shell, shift=UP * 0.14),
            pop_in(meta, shift=UP * 0.10),
            pop_in(attr, shift=UP * 0.10),
            run_time=self.dur("s02.doc", cap=0.8),
        )
        self.at("s02.hero")
        hero.save_state()
        hero.scale(0.92)
        self.play(
            pop_in(hero, shift=UP * 0.14),
            hero.animate.restore(),
            run_time=self.dur("s02.hero", cap=1.4),
            rate_func=ease_out_cubic,
        )
        self.at("s02.out")
        self.play(
            pop_in(seal, shift=UP * 0.12),
            run_time=min(0.55, self.dur("s02.out")),
        )
        store_shot(self, Group(plate, head, *chunks))


class S03Pocket(Scene):
    def build(self):
        plate = delivery_driver_plate()
        q = big("بأي ثمن؟", size=96, color=CREAM)
        lab = fit(big("خدمات… لو توصيل أغلى؟", size=52, color=C.GOLD_LIGHT), 5.6)
        copy_block = VGroup(q, lab).arrange(DOWN, buff=0.45, aligned_edge=RIGHT)
        copy_block.to_edge(LEFT, buff=0.72).shift(UP * 1.15)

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
        self.at("s03.q")
        self.play(
            write_rtl(q[0]),
            plate.animate.scale(1.06).shift(RIGHT * 0.15),
            run_time=self.dur("s03.q", cap=1.4),
        )
        self.at("s03.lab")
        self.play(pop_in(lab, shift=UP * 0.22), run_time=self.dur("s03.lab", cap=0.8))
        _end(self, plate, head, [halo, q_shadow, q, lab], "s03.out")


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
        self.at("s04.hero")
        price.save_state()
        price.scale(0.82)
        self.play(
            pop_in(price),
            price.animate.restore(),
            plate.animate.scale(1.05),
            run_time=self.dur("s04.hero", cap=1.0),
            rate_func=ease_out_cubic,
        )
        self.at("s04.unit")
        self.play(pop_in(unit, shift=UP * 0.2), run_time=self.dur("s04.unit", cap=0.8))
        _end(self, plate, head, [price, unit], "s04.out")


GAUGES = {
    "iraq": dict(
        photo="ch11_14/baghdad_night.jpg",
        value=46.42,
        accent=C.GOLD_LIGHT,
        deep=C.BAD,
        light=C.CREAM,
        center=(0.55, -0.48),
        radius=2.08,
        name="العراق",
        name_size=34,
        num_size=118,
        halo_opacity=0.55,
        display="46.4",
        prefix="حوالي",
        name_pos=(0.55, -3.52),
        num_pos=(0.55, -2.58),
    ),
}


def gauge_group(spec, value=None):
    """Settled clean 2D gauge: halo, static track/ticks, real-photo dial disc,
    dynamic arc/needle, and relationally placed name and value."""
    cx, cy = spec["center"]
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
    number = big("؟", size=108, color=spec["accent"])
    readout = VGroup(number, name).arrange(DOWN, buff=0.14)
    readout.next_to(disc, DOWN, buff=0.16)

    ends = VGroup()
    for val in (0, 100):
        a = math.radians(gauge_angle(val))
        lab = num(str(val), size=27 if r > 1.5 else 21, color=C.CREAM)
        dist = r + (0.82 if r > 1.5 else 0.46)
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
            darken=0.52,
            tint=0.28,
            scrims=(("top", 0.78, 0.40), ("bottom", 0.84, 0.44)),
        )
        gauges = {k: gauge_group(spec) for k, spec in GAUGES.items()}
        head = headline("أقل من النصف", size=66)
        head.head_buff = 0.16
        context = fit(
            rtl_row(
                big("الحكومة الرقمية", size=50, color=C.SKY_LIGHT),
                bignum("2025", size=54, color=C.SKY_LIGHT),
                big("— الدرجة من", size=34, color=SKY),
                bignum("100", size=38, color=SKY),
                buff=0.26,
            ),
            9.2,
        )
        context.to_edge(UP, buff=1.18).shift(RIGHT * 0.55)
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
        self.at("s05.iraq.name")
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
        self.at("s05.iraq.value")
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
        _end(self, plate, head, chunks, "s05.out")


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
        chip = _chip_emblem(radius=1.68)
        chip.to_edge(LEFT, buff=1.85).shift(DOWN * 0.18)
        chip_glow = glow((45, 212, 191), width=6.8, alpha=95)
        chip_glow.move_to(chip.get_center())

        now = big("رقاقة اليوم", size=60, color=CREAM)
        now.next_to(chip, DOWN, buff=0.55)
        clay = big("لوح طين", size=60, color=CREAM)
        clay.to_edge(RIGHT, buff=1.95).align_to(now, DOWN)

        tag_text = big("عبارة منقولة بلا مصدر رسمي منشور", size=36, color=C.GOLD_LIGHT)
        tag = pill(
            tag_text,
            CORAL,
            pad_x=0.72,
            pad_y=0.22,
            fill=C.SURFACE_DEEP,
            opacity=0.92,
            stroke_width=3,
        )
        tag.to_edge(UP, buff=1.28).shift(RIGHT * 0.55)

        head = headline("«حيث بدأت الكتابة، تبدأ الدولة الرقمية»", size=54)
        head.head_buff = 0.36
        return plate, head, [chip_glow, chip, clay, now, tag]

    def construct(self):
        plate, head, (chip_glow, chip, clay, now, tag) = self.build()
        chunks = [chip_glow, chip, clay, now, tag]
        if not getattr(self, "animate_mode", False):
            return _still(self, plate, head, chunks)
        head = _begin(self, plate, head, "s06.plate")
        self.at("s06.clay")
        self.play(
            pop_in(clay, shift=UP * 0.2),
            plate.animate.scale(1.05),
            run_time=self.dur("s06.clay", cap=1.2),
        )
        self.at("s06.now")
        self.play(
            pop_in(chip_glow),
            pop_in(chip, shift=UP * 0.18),
            pop_in(now, shift=UP * 0.2),
            run_time=self.dur("s06.now", cap=0.9),
        )
        self.at("s06.tag")
        self.play(pop_in(tag, shift=UP * 0.12), run_time=min(0.6, self.dur("s06.tag")))
        _end(self, plate, head, chunks, "s06.out")


class S07NameShrink(Scene):
    def build(self):
        plate = bg(
            "ziggurat_first.jpg",
            darken=0.72,
            tint=0.28,
            scrims=(("top", 0.72, 0.45), ("bottom", 0.82, 0.45)),
        )
        keep = fit(big("وزارة الاقتصاد الرقمي والحوكمة", size=64, color=CREAM), 12.4)
        keep.to_edge(UP, buff=1.25)

        drop1 = big("والعلوم", size=60, color=CORAL)
        drop1.to_edge(RIGHT, buff=1.45).shift(UP * 0.55).rotate(-0.15)

        drop2 = big("والتكنولوجيا", size=60, color=C.CORAL_LIGHT)
        drop2.to_edge(LEFT, buff=1.15).shift(DOWN * 0.35).rotate(0.13)

        q = big("ليش اختفى الباقي؟", size=64, color=GOLD)
        q.to_edge(DOWN, buff=0.95)
        return plate, None, [keep, drop1, drop2, q]

    def construct(self):
        plate, head, (keep, drop1, drop2, q) = self.build()
        if not getattr(self, "animate_mode", False):
            return _still(self, plate, head, [keep, drop1, drop2, q])
        head = _begin(self, plate, head, "s07.plate")
        self.at("s07.keep")
        self.play(write_rtl(keep[0]), run_time=self.dur("s07.keep", cap=1.2))

        drop1.save_state()
        drop1.shift(UP * 2.6).rotate(0.35)
        self.at("s07.drop1")
        self.play(drop1.animate.restore(), run_time=self.dur("s07.drop1", cap=1.1), rate_func=ease_out_cubic)

        drop2.save_state()
        drop2.shift(UP * 2.6).rotate(0.35)
        self.at("s07.drop2")
        self.play(drop2.animate.restore(), run_time=self.dur("s07.drop2", cap=1.1), rate_func=ease_out_cubic)

        self.at("s07.q")
        self.play(
            pop_in(q, shift=UP * 0.2),
            plate.animate.scale(1.05),
            run_time=self.dur("s07.q", cap=1.0),
        )
        _end(self, plate, head, [keep, drop1, drop2, q], "s07.out")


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
            [5.95, -3.30, 0],
            [3.35, -3.02, 0],
            [3.35, -2.05, 0],
            [0.85, -1.82, 0],
            [0.85, -2.78, 0],
            [-1.55, -2.55, 0],
            [-1.55, -1.62, 0],
            [-4.05, -1.40, 0],
        ]
        path_pair = path_mob(pts, color=GOLD, width=8, glow_width=24)
        path_glow, main_path = path_pair[0], path_pair[1]
        spurs = VGroup()
        for spur_pts in (
            [[3.35, -2.05, 0], [4.85, -1.88, 0]],
            [[-1.55, -2.55, 0], [-3.05, -2.38, 0]],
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
        self.at("s08.citizen")
        self.play(
            write_rtl(citizen[0]),
            pop_in(maze, shift=UP * 0.2),
            plate.animate.scale(1.05).shift(LEFT * 0.15),
            run_time=self.dur("s08.citizen", cap=1.0),
        )
        self.at("s08.path")
        self.play(
            Create(path_glow),
            Create(path[0]),
            FadeIn(path[1]),
            run_time=self.dur("s08.path", cap=2.6),
            rate_func=ease_out_cubic,
        )
        self.at("s08.door")
        self.play(pop_in(checks), pop_in(door), run_time=self.dur("s08.door", cap=0.9))
        _end(self, plate, head, chunks, "s08.out")
