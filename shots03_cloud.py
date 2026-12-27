"""Chapter 3 (S18-S20 + S19b Google/Commerce) — radical rebuild 2026-12-19. S19 rebuilt as a
server corridor that IS the timeline; S18/S20 passing, hero colour
unified. No section chip, logo top-left, cue words in cues-ch02_04.md.
"""

from manim import DOWN, Circle, DashedVMobject, Group, Dot, Line, Polygon, Scene, VGroup

from common import (CORAL, GOLD, TEAL, building_tower_3d, frame_3d_safe,
                    institutional_plaque_3d, qmark, rtl_row)
from components.shot_helpers import (CH02_PLATES, iraq_map_mob, path_mob,
                                     question_row, shot_big as big,
                                     shot_bignum as bignum, show_shot as show,
                                     support_icon)
from theme import C

CREAM = C.CREAM
ext_plate = CH02_PLATES.ext_plate
glow2 = CH02_PLATES.glow_mob
split_rel = CH02_PLATES.split_rel


class S18CloudPromise(Scene):
    """Fix dec25: the server corridor itself, full depth; ONE
    question, and داخل العراق as a glowing Iraq map. No icons,
    no repeated server medallion, no headline stack. helium7-A:
    «بلا قانون حماية عام» (script: الوثيقة مو قانوناً عاماً نافذاً
    لحماية البيانات الشخصية، ولحد التسجيل ما اننشر هيچ قانون).
    Cues: توطين/البيانات/داخل/البلد/سحابة/حماية."""
    def construct(self):
        halo = glow2((45, 212, 191), width=7.6, alpha=95)
        halo.move_to([3.9, 0.1, 0])
        iraq = iraq_map_mob(height=3.75)
        iraq.move_to([4.2, 0.6, 0])
        inside = big("داخل العراق", size=62, color=GOLD)
        inside.move_to([4.2, -2.5, 0])
        question = question_row("البيانات وين تنحفظ", size=70, color=CREAM,
                                qcolor=GOLD)
        if question.width > 6.9:
            question.scale(6.9 / question.width)
        question.move_to([-3.0, 1.65, 0])
        cloud_lab = big("سحابة وطنية", size=76, color=TEAL)
        if cloud_lab.width > 6.4:
            cloud_lab.scale(6.4 / cloud_lab.width)
        cloud_lab.move_to([-3.0, 0.25, 0])
        # helium13-C: local dark pool behind «سحابة وطنية» only --
        # teal over the pale racks/floor/orange cabinet read weak.
        cloud_pool = Group()
        for _ in range(2):  # doubled: one graduated pool was too faint
            _pool = glow2((7, 2, 24), width=9.6, alpha=228)
            _pool.scale_to_fit_height(3.1)
            _pool.move_to([-3.0, 0.25, 0])
            cloud_pool.add(_pool)
        shield = big("بلا قانون حماية عام", size=50, color=CORAL)
        shield.move_to([-3.0, -1.15, 0])
        plate_mob = ext_plate("s18_iraqi_cloud_promise.jpg", darken=0.58, tint=0.3,
                              focus=(0.55, 0.5), sat=1.16,
                              crop=(0.16, 0.0, 1.0, 1.0),
                              scrims=(("left", 0.84, 0.56), ("bottom", 0.84, 0.44),
                                      ("top", 0.66, 0.36)))
        show(self, "S18", plate_mob, None,
             [("توطين", Group(halo, cloud_pool), "fade"),
              ("البيانات", question, "rise"),
              ("داخل", iraq, "draw"), ("البلد", inside, "rise"),
              ("سحابة", cloud_lab, "rise"), ("حماية", shield, "rise")])

class S19CloudExists(Scene):
    """helium9-A: no framed panels, no plaques. One cinematic frame:
    the 2023 server corridor (right) melts at a soft seam into the
    cable racks of the Dec 2026 memo (left); year + verdict sit in
    the scene light at each side's foot, cloud-؟ and the RTL arrow
    ride the seam. Script: مركز قائم 2023 / استعداد ومذكرة كانون
    الأول 2026. Cues unchanged: انفتح/وعشرين/مذكرة/وطنية/وطنيةr.
    helium12-A: the shot must signify alone, without burning S19b
    (no Google/Commerce, no 13/14, no ≠ verdict): the subject is
    named («سحابة وطنية» over the cloud), the existing centre
    carries a SOLID teal cloud-check medallion + «آب» (opened Aug
    2023, script), and the 2026 side a DASHED gold memo-paper
    medallion -- built and working vs paper and preparation."""
    def construct(self):
        plate_mob = split_rel(
            "s19_national_cloud_2023.jpg", "s19_datacenter_transfer_2025.jpg", darken=0.74,
            tint=0.20, seam=0.5, rfocus=(0.52, 0.5), lfocus=(0.55, 0.5),
            rsat=1.14, lsat=1.18,
            scrims=(("top", 0.62, 0.36), ("bottom", 0.92, 0.50)))
        def side(year, label, sub, color, x):
            items = [bignum(year, size=104, color=color),
                     big(label, size=54, color=CREAM)]
            if sub:
                items.append(big(sub, size=42, color=color))
            mob = VGroup(*items).arrange(DOWN, buff=0.10)
            if mob.width > 5.6:
                mob.scale(5.6 / mob.width)
            # helium13-auditfix: raised so the dot of «آب» stands
            # clear above the photo's blue barrier stripe (it
            # crossed the dot); both sides keep one baseline.
            mob.move_to([x, -1.78, 0])
            return mob
        y23 = side("2023", "مركز قائم", "آب", TEAL, 3.55)
        y25 = side("2026", "استعداد ومذكرة", "كانون الأول", GOLD, -3.55)
        # True-3D status monuments: standing 3D datacenter tower (right)
        # vs 3D memo plaque (left) -- built and working vs paper and preparation.
        med23 = building_tower_3d(
            floors=4,
            width=1.45,
            depth=1.05,
            floor_height=0.34,
            accent=TEAL,
            body_color=C.TEAL_DEEP,
            icon_name="cloud-check-fill",
            tilt_deg=(10, -14),
        )
        frame_3d_safe(med23)
        med23.scale_to_fit_height(2.15).move_to([3.55, 1.05, 0])
        med25 = institutional_plaque_3d(
            title="مذكرة تعاون",
            subtitle="تحضير واستعداد",
            icon_name="file-earmark-text-fill",
            width=3.65,
            height=1.95,
            depth=0.30,
            accent=GOLD,
            body_color=C.AMBER_DARK,
            title_size=40,
            subtitle_size=38,
            tilt_deg=(10, 12),
        )
        frame_3d_safe(med25)
        med25.move_to([-3.55, 1.05, 0])
        halo23 = glow2((45, 212, 191), width=7.2, alpha=78)
        halo23.move_to([3.55, -1.9, 0])
        halo25 = glow2((240, 180, 41), width=7.2, alpha=78)
        halo25.move_to([-3.55, -1.9, 0])
        shaft = Line([1.25, 0.15, 0], [-0.85, 0.15, 0], color=GOLD,
                     stroke_width=14)
        head = Polygon([-0.85, 0.48, 0], [-0.85, -0.18, 0],
                       [-1.42, 0.15, 0], fill_color=GOLD,
                       fill_opacity=1, stroke_width=0)
        dots = VGroup(*[Dot([x, 0.15, 0], radius=0.09, color=TEAL)
                        for x in (1.25, 0.3, -0.6)])
        cloud_glyph = support_icon("cloud-fill", TEAL, 1.5)
        cloud_glyph.move_to([0, 1.55, 0])
        cloud_q = qmark(size=100, color=GOLD)
        cloud_q.move_to([0, 1.52, 0])
        cloud = Group(cloud_glyph, cloud_q)
        cloud_name = big("سحابة وطنية", size=52, color=CREAM)
        if cloud_name.width > 3.6:
            cloud_name.scale(3.6 / cloud_name.width)
        cloud_name.move_to([0, 2.82, 0])
        arrow = VGroup(shaft, head, dots)
        show(self, "S19", plate_mob, None,
             [("انفتح", halo23, "fade"),
              ("وعشرين", Group(y23, med23), "pop"),
              ("مذكرة", halo25, "fade"),
              ("وطنية", Group(y25, med25), "pop"),
              ("وطنيةr", Group(arrow, cloud, cloud_name), "draw")])


class S19bGoogleCommerce(Scene):
    """helium5-A: a visual scene, not a PowerPoint wall. One RTL
    timeline over the server corridor: 13 Dec -- meeting, Google +
    Commerce, preparing a memo; 14 Dec -- signing with Commerce
    ONLY. One verdict line under it: «مذكرة واستعداد ≠ مركز
    مشتغل» (script). Qualifier paragraphs deleted for air.
    Cues: اجتمع/غوغل/كوميرس/مذكرة/وقّعت/استعداد/مشتغل/ملزماً."""
    def construct(self):
        plate_mob = ext_plate("s19b_cloud_timeline_infrastructure.jpg", darken=0.4, tint=0.46,
                              focus=(0.5, 0.45), sat=1.14,
                              scrims=(("top", 0.92, 0.44),
                                      ("bottom", 0.92, 0.52)))
        def node(x, day, icon_name, color, title, sub, sub_color):
            date = rtl_row(bignum(day, size=92, color=color),
                           big("كانون الأول", size=40, color=CREAM),
                           buff=0.26)
            date.move_to([x, 2.18, 0])
            halo = glow2((45, 212, 191) if color == TEAL else (240, 180, 41),
                         width=5.6, alpha=80)
            halo.move_to([x, 0.55, 0])
            med = Circle(radius=1.02, fill_color=C.SURFACE_DEEP,
                         fill_opacity=0.94, stroke_color=color,
                         stroke_width=6)
            med.move_to([x, 0.55, 0])
            glyph = support_icon(icon_name, color, 1.15)
            glyph.move_to([x, 0.55, 0])
            lab = big(title, size=46, color=CREAM)
            if lab.width > 4.7:
                lab.scale(4.7 / lab.width)
            lab.move_to([x, -1.02, 0])
            sub_lab = big(sub, size=42, color=sub_color)
            if sub_lab.width > 4.7:
                sub_lab.scale(4.7 / sub_lab.width)
            sub_lab.move_to([x, -1.72, 0])
            return (Group(halo, date, med, glyph), lab, sub_lab)
        meet, meet_lab, meet_sub = node(
            3.9, "13", "people-fill", TEAL,
            "اجتماع غوغل وكوميرس", "تهيئة مذكرة", TEAL)
        sign, sign_lab, sign_sub = node(
            -3.9, "14", "file-earmark-check-fill", GOLD,
            "توقيع كوميرس فقط", "مذكرة تعاون", GOLD)
        # RTL path between the two days, arrow pointing left (later)
        shaft = Line([2.7, 0.55, 0], [-2.55, 0.55, 0], color=GOLD,
                     stroke_width=10, stroke_opacity=0.95)
        shaft_glow = Line([2.7, 0.55, 0], [-2.55, 0.55, 0], color=GOLD,
                          stroke_width=34, stroke_opacity=0.2)
        tip = Polygon([-2.55, 0.85, 0], [-2.55, 0.25, 0],
                      [-3.15, 0.55, 0], fill_color=GOLD,
                      fill_opacity=1, stroke_width=0)
        path = VGroup(shaft_glow, shaft, tip)
        verdict = rtl_row(big("مذكرة واستعداد", size=56, color=GOLD),
                          bignum("≠", size=76, color=CORAL),
                          big("مركز مشتغل", size=56, color=CREAM),
                          buff=0.34)
        if verdict.width > 8.6:
            verdict.scale(8.6 / verdict.width)
        verdict.move_to([0, -2.85, 0])
        year = bignum("2026", size=46, color=GOLD)
        year.move_to([0, 3.38, 0])
        # no headline: it repeated the 13 Dec label word for word
        show(self, "S19b", plate_mob, None,
             [("اجتمع", Group(meet, year), "pop"),
              ("غوغل", meet_lab, "rise"),
              ("كوميرس", path, "draw"),
              ("مذكرة", meet_sub, "rise"),
              ("وقّعت", Group(sign, sign_lab, sign_sub), "rise"),
              ("استعداد", None, "none"),
              ("مشتغل", verdict, "pop"),
              ("ملزماً", None, "none")])


class S20CloudQuestion(Scene):
    """helium9-A radical: a fork in the corridor, not flat rows with
    an orphan ؟. The existing centre is one glowing cloud node
    (؟ inside it, right); two light paths diverge left from it --
    up to «يكمّل الموجود؟», down to «خط ثاني بصفّه؟» -- over the
    real corridor in depth. Closing questions along the floor.
    Script: تكملون الموجود لو تفتحون خط ثاني بصفّه؟ بأي كلفة؟
    ومنو يملك البيانات؟ Cues unchanged."""
    def construct(self):
        # helium13-C: the CERN corridor already carries S18/S19;
        # a third server wall in a row flattened the chapter.
        # Baghdad at night from the ISS (public domain, NASA --
        # ch11_14/baghdad_night.jpg): the city's
        # own light network under the fork, no servers at all.
        plate_mob = ext_plate("s20_cloud_parallel_or_continue.jpg",
                              darken=0.60, tint=0.34,
                              focus=(0.38, 0.58), sat=1.18, blur=2,
                              zoom=1.18,
                              scrims=(("right", 0.82, 0.55),
                                      ("left", 0.82, 0.58),
                                      ("top", 0.80, 0.44),
                                      ("bottom", 0.90, 0.50)))
        source = rtl_row(big("مركز موجود من", size=58, color=CREAM),
                         bignum("2023", size=68, color=GOLD), buff=0.3)
        source.move_to([1.15, 3.12, 0])
        halo = glow2((45, 212, 191), width=6.4, alpha=92)
        halo.move_to([3.85, 0.05, 0])
        cloud_glyph = support_icon("cloud-fill", TEAL, 2.1)
        cloud_glyph.move_to([3.85, 0.05, 0])
        cloud_q = qmark(size=140, color=GOLD)
        cloud_q.move_to([3.85, 0.02, 0])
        node = Group(halo, cloud_glyph, cloud_q)
        # diverging paths from the node to each option (RTL: leftwards)
        path_up = path_mob([[2.75, 0.45, 0], [1.2, 1.05, 0],
                            [-0.02, 1.38, 0]], color=TEAL, width=9,
                           glow_width=30)
        tip_up = Polygon([-0.02, 1.62, 0], [-0.02, 1.14, 0],
                         [-0.58, 1.38, 0], fill_color=TEAL,
                         fill_opacity=1, stroke_width=0)
        path_dn = path_mob([[2.75, -0.35, 0], [1.2, -0.85, 0],
                            [-0.02, -1.12, 0]], color=GOLD, width=9,
                           glow_width=30)
        tip_dn = Polygon([-0.02, -0.88, 0], [-0.02, -1.36, 0],
                         [-0.58, -1.12, 0], fill_color=GOLD,
                         fill_opacity=1, stroke_width=0)
        opt_up = big("يكمّل الموجود؟", size=86, color=C.TEAL_LIGHT)
        if opt_up.width > 5.3:
            opt_up.scale(5.3 / opt_up.width)
        opt_up.move_to([-3.75, 1.42, 0])
        opt_dn = big("خط ثاني بصفّه؟", size=86, color=GOLD)
        if opt_dn.width > 5.3:
            opt_dn.scale(5.3 / opt_dn.width)
        opt_dn.move_to([-3.75, -1.08, 0])
        closing = big("بأي كلفة؟ ومنو يملك البيانات؟", size=56, color=CREAM)
        if closing.width > 8.6:
            closing.scale(8.6 / closing.width)
        closing.move_to([0.35, -2.92, 0])
        # helium13-C: local dark pools so every line holds over
        # the bright city-light network (graduated, no slabs).
        source_pool = glow2((8, 2, 26), width=8.6, alpha=168)
        source_pool.scale_to_fit_height(2.3)
        source_pool.move_to([1.15, 3.12, 0])
        opt_pool = glow2((8, 2, 26), width=7.8, alpha=182)
        opt_pool.scale_to_fit_height(4.9)
        opt_pool.move_to([-3.75, 0.17, 0])
        closing_pool = glow2((8, 2, 26), width=9.8, alpha=176)
        closing_pool.scale_to_fit_height(2.1)
        closing_pool.move_to([0.35, -2.92, 0])
        show(self, "S20", plate_mob, None,
             [("الموجود", node, "pop"),
              ("تكملون", None, "none"),
              ("موجودr", Group(source_pool, source), "rise"),
              ("يكمّلها", Group(path_up, tip_up), "draw"),
              ("يكمّلهاr", Group(opt_pool, opt_up), "rise"),
              ("خط ثاني بصفّه؟", Group(path_dn, tip_dn), "draw"),
              ("خط ثاني بصفّه؟r", Group(closing_pool, opt_dn), "rise"),
              ("يملك", closing, "pop")])

