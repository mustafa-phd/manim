"""Chapter 6 (S37-S44) radical rebuild: road through Baghdad arcades,
two calendars physically overlapping, a growing paper stack, two faces,
two threads knotting, the vote moment, a crane-arm timeline, a CV
production line with a dark missing station. No headlines, no text in
the bottom 20%, one hero colour per shot. Cue order: cues-ch05_07.md."""

from manim import DOWN, LEFT, RIGHT, UP, Circle, Dot, Group, Line, Polygon, Rectangle, RoundedRectangle, Scene, VGroup, VMobject

from common import (CORAL, GOLD, TEAL, VIOLET, big, bignum, deep_icon, fit,
                    frame_3d_safe, institutional_plaque_3d, rtl_row, uniform_fit)
from components.shot_helpers import CH05_PLATES, cine_cued as cine
from theme import C

CREAM = C.CREAM
clean_photo = CH05_PLATES.clean_photo
glow_ellipse = CH05_PLATES.glow_ellipse
glow_mob = CH05_PLATES.glow_mob
plate2 = CH05_PLATES.plate2


def plate_crop(name, crop, **kwargs):
    return CH05_PLATES.plate2(name, crop=crop, **kwargs)


def calendar_sheet(width, height, color, lit=(), title="", sub=""):
    """A wall-calendar sheet: header band + day grid, some days lit."""
    sheet = RoundedRectangle(corner_radius=0.09, width=width, height=height,
                             fill_color=C.PAPER, fill_opacity=1,
                             stroke_color=color, stroke_width=5)
    band = Rectangle(width=width - 0.12, height=1.22, fill_color=color,
                     fill_opacity=1, stroke_width=0)
    band.move_to([0, height / 2 - 0.67, 0])
    head = VGroup(big(title, size=40, color=CREAM),
                  big(sub, size=34, color=CREAM)).arrange(DOWN, buff=0.08)
    fit(head, width - 0.5).move_to(band.get_center())
    days = VGroup()
    cols, rows = 7, 4
    cw, ch = (width - 0.7) / cols, (height - 2.1) / rows
    for i in range(cols * rows):
        r, c = divmod(i, cols)
        cell = RoundedRectangle(
            corner_radius=0.05, width=cw - 0.09, height=ch - 0.09,
            fill_color=GOLD if i in lit else C.SAND,
            fill_opacity=1 if i in lit else 0.75, stroke_width=0)
        cell.move_to([-width / 2 + 0.35 + cw * (c + 0.5),
                      height / 2 - 1.6 - ch * (r + 0.5), 0])
        days.add(cell)
    return VGroup(sheet, band, head, days)


class S37Timeline(Scene):
    """Balanced staggered 2-above / 2-below RTL origin timeline over the
    Baghdad arcades: four uniform >=38pt 3D plaques (two above, two below)
    inside 80% SMPTE safe bounds, clear of the top-left logo, with generous
    whitespace, straight vertical gold leaders, glowing stations, and a
    cleanly padded attribution pill for the May-2025 estimate."""
    def construct(self):
        plate_mob = plate2("s37_ministry_origin_timeline.jpg", focus=(0.5, 0.45), darken=0.40,
                           tint=0.30, warm=0.04, sat=0.82, blur=2.6,
                           scrims=(("top", 0.88, 0.52), ("bottom", 0.55, 0.34)),
                           glow=(0.5, 0.72, (255, 170, 70), 36))

        rail_y = -0.20
        rail_right, rail_left = 4.75, -4.75
        path = Line([rail_right, rail_y, 0], [rail_left, rail_y, 0],
                    color=GOLD, stroke_width=6, stroke_opacity=0.95)
        arrow = Polygon(
            [rail_left - 0.34, rail_y, 0],
            [rail_left + 0.04, rail_y + 0.19, 0],
            [rail_left + 0.04, rail_y - 0.19, 0],
            fill_color=GOLD, fill_opacity=0.95, stroke_width=0,
        )
        timeline_rail = Group(path, arrow)
        items = [(timeline_rail, "create", "s37.road")]

        # RTL chronological order (right = earliest, left = latest) alternating
        # above and below the central gold rail so every plaque fits >=38pt
        # Arabic text with zero shrinking and generous air gaps.
        stations_spec = [
            # (station_x, plaque_x, plaque_y, is_top, when, what, cue, icon_name)
            (4.20, 3.10, 1.48, True, "نحو أيار 2025", "نقاش الوزارة", "s37.apr", "calendar-event-fill"),
            (1.40, 3.10, -2.02, False, "أيلول 2025", "انتهت المستشارية", "s37.sep", "clock-history"),
            (-1.40, -3.10, 1.48, True, "حزيران 2026", "دراسة الجدوى", "s37.jun", "file-earmark-text-fill"),
            (-4.20, -3.10, -2.02, False, "تشرين الأول 2026", "تصويت البرلمان", "s37.oct", "bank"),
        ]

        plaque_w, plaque_h = 5.72, 2.14
        for sx, px, py, is_top, when, what, cue, ic_name in stations_spec:
            plaque_mob = institutional_plaque_3d(
                title=when,
                subtitle=what,
                icon_name=None,
                width=plaque_w,
                height=plaque_h,
                depth=0.22,
                accent=GOLD,
                body_color=C.BG,
                title_size=40,
                subtitle_size=39,
                tilt_deg=(6, -6),
            )
            frame_3d_safe(plaque_mob)
            plaque_mob.move_to([px, py, 0])

            station_icon = deep_icon(ic_name, GOLD, height=0.34)
            station_ring = Circle(
                radius=0.34,
                fill_color=C.BG,
                fill_opacity=0.96,
                stroke_color=GOLD,
                stroke_width=4,
            )
            station = Group(
                glow_mob((240, 180, 41), 1.25, 130),
                station_ring,
                station_icon,
            )
            station.move_to([sx, rail_y, 0])

            if is_top:
                leader = Line(
                    [sx, plaque_mob.get_bottom()[1] - 0.04, 0],
                    [sx, rail_y + 0.36, 0],
                    color=GOLD, stroke_width=4, stroke_opacity=0.82,
                )
            else:
                leader = Line(
                    [sx, rail_y - 0.36, 0],
                    [sx, plaque_mob.get_top()[1] + 0.04, 0],
                    color=GOLD, stroke_width=4, stroke_opacity=0.82,
                )

            if cue == "s37.apr":
                # Attribution pill cleanly separated above the May-2025 plaque
                # inside SMPTE safe bounds and far clear of the top-left logo.
                attrib_txt = big("برواية السنة ونص · تقديراً", size=40, color=GOLD)
                attrib_bg = RoundedRectangle(
                    corner_radius=0.18,
                    width=attrib_txt.width + 0.52,
                    height=attrib_txt.height + 0.22,
                    fill_color=C.BG,
                    fill_opacity=0.94,
                    stroke_color=GOLD,
                    stroke_width=2.5,
                    stroke_opacity=0.82,
                )
                attrib_txt.move_to(attrib_bg.get_center())
                attrib_pill = Group(attrib_bg, attrib_txt)
                attrib_pill.next_to(plaque_mob, UP, buff=0.14)
                attrib_pill.align_to(plaque_mob, RIGHT)
                items += [
                    (leader, "create", cue),
                    (station, "grow", cue),
                    (plaque_mob, "up", cue),
                    (attrib_pill, "up", cue),
                ]
            else:
                items += [
                    (leader, "create", cue),
                    (station, "grow", cue),
                    (plaque_mob, "up", cue),
                ]

        cine(self, plate_mob, items)





class S38Overlap(Scene):
    """helium7-B rebuilt on S37's plaque language, one RTL month
    axis Apr(right)..Sep(left) 2025, equal month cells. The
    advisership bar is CUT with a sharp square edge at the end
    of Sep 2025; continuation chevrons point right (the past)
    only, labelled from Nov 2022. The ministry-discussion bar
    starts نحو أيار 2025 (May cell = uncertainty zone, solid
    from mid-May) and runs left with future chevrons to 2026.
    Overlap mid-May..end-Sep solid, dashed back to 1 May:
    the script's «بحدود أربعة لخمسة أشهر», never an exact 5."""
    def construct(self):
        plate_mob = plate2("planning_desk.jpg", focus=(0.5, 0.45),
                           darken=0.34, tint=0.34, sat=0.72, blur=3.2,
                           scrims=(("top", 0.82, 0.46), ("bottom", 0.86, 0.50)))
        mw, xr, xl = 1.9, 5.7, -5.7  # axis inside safe area
        may1, mid_may = xr - mw, xr - 1.5 * mw      # 3.8, 2.85
        sep_end = xl                                 # end of Sep

        def plaque(mob, color, x, y):
            fit(mob, 8.6).move_to([x, y, 0])
            bg = RoundedRectangle(
                corner_radius=0.16, width=mob.width + 0.62,
                height=mob.height + 0.40, fill_color=C.BG,
                fill_opacity=0.92, stroke_color=color, stroke_width=3,
                stroke_opacity=0.80).move_to(mob.get_center())
            return Group(bg, mob)

        def bar(x_from, x_to, y, color, opacity=0.95):
            return Rectangle(width=x_from - x_to, height=0.62,
                             fill_color=color, fill_opacity=opacity,
                             stroke_width=0).move_to(
                                 [(x_from + x_to) / 2, y, 0])

        # helium10-B: ONE scale. The Apr..Sep 2025 axis is the
        # only ruler; both bars run on it and their off-scale
        # continuations (2022 past / 2026 future) are marked with
        # break slashes where they leave the axis, never drawn
        # as if the extension shared the month scale. The overlap
        # is one translucent zone + one bracket, both spanning
        # exactly mid-May..end-Sep; guides/chevrons/dots deleted.
        # helium11-B: the two tracks are separated vertically
        # with a clear gap; each track's title sits above its
        # own bar and the discussion plaque no longer touches
        # the advisership bar. One month axis below both.
        adv_y, dis_y = 2.25, -0.55
        zone = Rectangle(width=mid_may - sep_end,
                         height=adv_y - dis_y + 0.62,
                         fill_color=GOLD, fill_opacity=0.13,
                         stroke_color=GOLD, stroke_width=2,
                         stroke_opacity=0.45).move_to(
                             [(mid_may + sep_end) / 2,
                              (adv_y + dis_y) / 2, 0])
        # advisership: from the past (right, Nov 2022) to a sharp
        # cut at end-Sep.
        adv_lab = plaque(big("مستشارية الدراجي · من تشرين الثاني 2022 حتى أيلول 2025",
                             size=46, color=TEAL), TEAL, 0.85, 3.15)
        adv_bar = bar(6.30, sep_end, adv_y, TEAL)  # F2: off the edge
        adv_break = VGroup(*[
            Line([xr + dx - 0.09, adv_y - 0.34, 0],
                 [xr + dx + 0.09, adv_y + 0.34, 0],
                 color=C.BG, stroke_width=7)
            for dx in (-0.10, 0.14)])
        adv_cut = Line([sep_end, adv_y + 0.44, 0],
                       [sep_end, adv_y - 0.44, 0],
                       color=CREAM, stroke_width=8)
        # discussion: نحو أيار (uncertainty over the May cell),
        # solid from mid-May, on to 2026 (off-scale, break-marked).
        # نحو أيار 2025 is تقديراً برواية السنة ونص (script
        # line 33) -- second line inside the plaque.
        dis_line = big("نقاش الوزارة · يبدأ نحو أيار 2025 ويستمر إلى 2026",
                       size=46, color=GOLD)
        dis_text = VGroup(
            dis_line,
            big("برواية السنة ونص · تقديراً", size=48, color=CREAM))  # helium13-D: enlarged only
        dis_text.arrange(DOWN, buff=0.10)
        dis_lab = plaque(dis_text, GOLD, 0.85, 0.75)
        # helium12-G: shift the whole plaque (text/size untouched)
        # left until its right edge sits exactly on mid_may, so it
        # no longer crosses the white mid-May start dot's x.
        dis_lab.shift(LEFT * (dis_lab.get_right()[0] - mid_may))
        dis_uncertain = bar(may1, mid_may, dis_y, GOLD, opacity=0.38)
        dis_bar = bar(mid_may, -6.30, dis_y, GOLD)  # F2: off the edge
        dis_break = VGroup(*[
            Line([xl + dx - 0.09, dis_y - 0.34, 0],
                 [xl + dx + 0.09, dis_y + 0.34, 0],
                 color=C.BG, stroke_width=7)
            for dx in (-0.14, 0.10)])
        dis_start = Dot([mid_may, dis_y, 0], radius=0.11, color=CREAM)
        bracket = VGroup(
            Line([mid_may, -1.25, 0], [sep_end, -1.25, 0], color=CREAM,
                stroke_width=7),
            Line([mid_may, -1.07, 0], [mid_may, -1.43, 0], color=CREAM,
                stroke_width=6),
            Line([sep_end, -1.07, 0], [sep_end, -1.43, 0], color=CREAM,
                stroke_width=6))
        # F2: range written for RTL reading (4 first, rightmost,
        # then 5) -- "4–5" read reversed on the RTL axis.
        badge = plaque(rtl_row(bignum("5–4", size=64, color=GOLD),
                               big("أشهر تداخل", size=46, color=CREAM),
                               buff=0.26), GOLD, (mid_may + sep_end) / 2, -1.80)
        axis = Line([xr, -2.62, 0], [xl, -2.62, 0], color=GOLD,
                    stroke_width=5, stroke_opacity=0.95)
        # the time arrow itself, pointing LEFT at the September
        # end of the RTL axis (نيسان right, أيلول left).
        axis_arrow = Polygon([xl - 0.30, -2.62, 0],
                             [xl + 0.02, -2.44, 0],
                             [xl + 0.02, -2.80, 0],
                             fill_color=GOLD, fill_opacity=0.95,
                             stroke_width=0)
        # month cells: boundary ticks on the axis, each label
        # centred in its own cell at one size; the year stands
        # once, above the April (right) end of the axis, so
        # «نيسان» is never widened out of its cell by «2025».
        ticks = Group()
        for i in range(7):
            bx = xr - mw * i
            ticks.add(Line([bx, -2.46, 0], [bx, -2.78, 0],
                           color=CREAM, stroke_width=4,
                           stroke_opacity=0.85))
        for i, name in enumerate(["نيسان", "أيار", "حزيران", "تموز",
                                  "آب", "أيلول"]):
            cx = xr - mw * (i + 0.5)
            station = Group(Dot([cx, -2.62, 0], radius=0.085, color=GOLD),
                            Circle(radius=0.17, stroke_color=CREAM,
                                   stroke_width=4).move_to([cx, -2.62, 0]))
            lab = big(name, size=42, color=CREAM)
            # F2: cell is 1.9 wide; 1.70 left حزيران/تموز and
            # أيار/نيسان touching. 1.48 keeps a real gap.
            fit(lab, 1.48)
            lab.move_to([cx, -3.18, 0])
            ticks.add(station, lab)
        year = bignum("2025", size=38, color=GOLD)
        year.move_to([xr - 0.55, -2.22, 0])
        cine(self, plate_mob,
             [(adv_bar, "bar", "s38.adviser"),
              (adv_break, "fade", "s38.adviser"),
              (adv_cut, "create", "s38.adviser"),
              (adv_lab, "up", "s38.adviser"),
              (dis_uncertain, "fade", "s38.idea"),
              (dis_bar, "bar", "s38.idea"),
              (dis_break, "fade", "s38.idea"),
              (dis_start, "grow", "s38.idea"),
              (dis_lab, "up", "s38.idea"),
              (zone, "fade", "s38.overlap"),
              (bracket, "create", "s38.overlap"),
              (Group(axis, axis_arrow, ticks, year), "create",
               "s38.overlap"),
              (badge, "zoom", "s38.badge")])

class S39Study133(Scene):
    """helium2 dec26: two documents, kept apart. Script: دراسة
    الجدوى بحزيران 2026 أوصت بجهة متخصصة (بعد تشكيل حكومة
    علي الزيدي, no «1 شهر» anywhere), and separately a reported
    دراسة من 133 صفحة بلا وثيقة منشورة تثبت سياق الرقم, then
    «فينشرون الدراسة ودراسة الجدوى، إذا چانتا وثيقتين؟». The
    old shot fused 133 pages onto the June feasibility study
    and invented 9/1-month measures; both measures deleted."""
    def construct(self):
        plate_mob = plate2("ch08_10/paper_stack.jpg", focus=(0.42, 0.5),
                           darken=0.86, tint=0.12, flip=True, sat=1.08,
                           scrims=(("left", 0.86, 0.58), ("top", 0.45, 0.3),
                                   ("bottom", 0.55, 0.34)),
                           glow=(0.72, 0.45, (255, 190, 90), 34))
        divider = Line([0.2, 2.9, 0], [0.2, -1.95, 0], color=GOLD,
                       stroke_width=4, stroke_opacity=0.65)
        # right, first spoken: the June 2026 feasibility study
        feas = VGroup(
            big("دراسة الجدوى", size=76, color=TEAL),
            big("حزيران 2026", size=58, color=CREAM),
            big("أوصت بجهة متخصصة", size=50, color=CREAM))
        feas.arrange(DOWN, buff=0.30)
        fit(feas, 5.6).move_to([3.55, 0.85, 0])
        # helium4-B: teal/cream on white paper failed contrast;
        # dark indigo plaque behind the feasibility block only.
        feas_bg = RoundedRectangle(
            corner_radius=0.18, width=feas.width + 0.7,
            height=feas.height + 0.6, fill_color=C.BG,
            fill_opacity=0.84, stroke_color=TEAL, stroke_width=2.5,
            stroke_opacity=0.6).move_to(feas.get_center())
        feas = Group(feas_bg, feas)
        # left, second spoken: the reported 133-page study
        hero = rtl_row(bignum("133", size=170, color=GOLD),
                       big("صفحة", size=62, color=CREAM), buff=0.30)
        fit(hero, 5.6).move_to([-3.35, 1.55, 0])
        reported = VGroup(
            big("دراسة منقولة عن الوزير", size=50, color=CREAM),
            big("بلا وثيقة منشورة", size=50, color=CORAL))
        reported.arrange(DOWN, buff=0.22)
        fit(reported, 5.6).move_to([-3.35, -0.55, 0])
        question = big("وثيقتين لو وحدة؟", size=66, color=GOLD)
        fit(question, 7.5).move_to([0.2, -2.75, 0])
        cine(self, plate_mob,
             [(divider, "create", "s39.feasibility"),
              (feas, "up", "s39.feasibility"),
              (hero, "zoom", "s39.hero"),
              (reported, "up", "s39.reported"),
              (question, "zoom", "s39.two")])

class S40TwoStories(Scene):
    """helium9-B: visual parity. Two IDENTICAL cards -- same
    size, border, rhythm, one multicolour icon each -- so
    neither account is dressed above the other: no personal
    portrait for one side and no ؟ doubting the other; both
    are reported statements (نقل تصريح). Script line 31:
    الدراجي بتصريحات تشرين الثاني: قرار اقتصادي بدأ قبل سنة
    ونص؛ وكالة الأنباء العراقية نقلت 15 تشرين الأول عن رياض
    التميمي: الحقيبة راحت لكتلة خدمات."""
    def construct(self):
        plate_mob = plate2("greenzone.jpg", focus=(0.5, 0.5), darken=0.55,
                           tint=0.28, sat=1.1,
                           scrims=(("bottom", 0.72, 0.42), ("top", 0.55, 0.36)))

        # helium10-B parity, measured: both cards carry a
        # TWO-line top at the same size, the icon centred in an
        # identical disc, and the attribution at the same size
        # (no per-card fit() shrinking one side's type). The
        # words under the cards sit on identical dark plaques
        # so neither account is dressed above the other.
        def story_card(x, color, icon_name, top_lines, bottom_lines):
            card = RoundedRectangle(
                corner_radius=0.14, width=4.35, height=3.75,
                fill_color=C.BG, fill_opacity=0.92,
                stroke_color=color, stroke_width=5).move_to([x, 0.95, 0])
            top = VGroup(*[big(line, size=28, color=CREAM)
                           for line in top_lines])
            top.arrange(DOWN, buff=0.10)
            disc = Circle(radius=0.60, fill_color=C.SURFACE_DEEP,
                          fill_opacity=0.95, stroke_color=color,
                          stroke_width=3, stroke_opacity=0.75)
            icon_mob = deep_icon(icon_name, color, height=0.82)
            icon_mob.move_to(disc.get_center())
            bottom = VGroup(*[big(line, size=32, color=CREAM)
                              for line in bottom_lines])
            bottom.arrange(DOWN, buff=0.08)
            # helium11-B: identical fixed slots in both cards --
            # top, disc and attribution at the same heights, so
            # the two cards are measured twins.
            disc.move_to([x, 0.95, 0])
            icon_mob.move_to(disc.get_center())
            top.move_to([x, 2.18, 0])
            bottom.move_to([x, -0.28, 0])
            return Group(card, top, Group(disc, icon_mob), bottom)

        # right, first spoken: al-Darraji's own statements
        right_card = story_card(3.50, TEAL, "megaphone-fill",
                                ("تصريحات الدراجي", "تشرين الثاني"),
                                ("حسب", "الدراجي"))
        # left: the agency's report of al-Tamimi, same card
        left_card = story_card(-3.50, VIOLET, "newspaper",
                               ("وكالة الأنباء العراقية",
                                "15 تشرين الأول"),
                               ("نقلاً عن", "رياض التميمي"))

        def words(x, color, line1, line2):
            mob = VGroup(big(line1, size=54, color=color),
                         big(line2, size=48, color=CREAM))
            mob.arrange(DOWN, buff=0.12)
            mob.move_to([x, -2.08, 0])
            bg = RoundedRectangle(
                corner_radius=0.16, width=4.70, height=1.85,
                fill_color=C.BG, fill_opacity=0.86,
                stroke_color=color, stroke_width=3,
                stroke_opacity=0.70).move_to([x, -2.08, 0])
            return Group(bg, mob)

        right_words = words(3.55, TEAL, "قرار اقتصادي",
                            "بدأ قبل سنة ونص")
        left_words = words(-3.55, VIOLET, "الحقيبة راحت",
                           "لكتلة خدمات")
        # helium11-B: one shared scale for both word blocks --
        # neither side's type shrinks alone.
        _scale = min(1.0, 4.35 / max(right_words[1].width,
                                     left_words[1].width))
        for _w in (right_words, left_words):
            _w[1].scale(_scale)
        # helium13-auditfix: pill shrunk and raised -- its lower
        # edge stood over both card borders; now clear air sits
        # between pill bottom and the card tops.
        vs_text = big("روايتان", size=44, color=GOLD)
        vs_bg = RoundedRectangle(
            corner_radius=0.28, width=vs_text.width + 0.55,
            height=vs_text.height + 0.30, fill_color=C.BG,
            fill_opacity=0.90, stroke_color=GOLD, stroke_width=3)
        vs_bg.move_to([0, 3.40, 0])
        vs_text.move_to(vs_bg.get_center())
        vs = Group(vs_bg, vs_text)
        cine(self, plate_mob,
             [(right_card, "right", "s40.darraji"),
              (right_words, "up", "s40.right_words"),
              (left_card, "grow", "s40.left_words"),
              (left_words, "up", "s40.left_words"),
              (vs, "grow", "s40.vs")])


class S41BothExplain(Scene):
    """fix4: same real boardroom and head chair, cropped tighter so
    the table and chair fill the lower frame (no empty carpet third);
    type is smaller, inset from both edges and lowered into one
    vertical rhythm with the two lit paths. Photo: boardroom.jpg,
    CC0, Benjamin Child (SOURCES-ch02_04)."""
    def construct(self):
        plate_mob = plate_crop("ch02_04/boardroom.jpg",
                               (0.18, 0.26, 0.82, 0.96), focus=(0.5, 0.62),
                               darken=0.60, tint=0.26, sat=0.62,
                               scrims=(("top", 0.66, 0.40),
                                       ("bottom", 0.52, 0.34),
                                       ("left", 0.52, 0.40),
                                       ("right", 0.52, 0.40)),
                               glow=(0.5, 0.58, (255, 190, 90), 44))
        def trail(x_from, color):
            # helium4-B: threads lightened (8 -> 4.5) so قد تفسّر
            # stays the hero and the arcs read as links, not bars.
            path = VMobject(color=color, stroke_width=4.5,
                            stroke_opacity=0.88)
            path.set_points_smoothly(
                [[x_from, 0.48, 0], [x_from * 0.72, 0.18, 0],
                 [x_from * 0.34, -0.05, 0],
                 [0.42 if x_from > 0 else -0.42, 0.12, 0]])
            dot = Group(glow_mob((240, 180, 41), 0.8, 110),
                        Dot(radius=0.09, color=color))
            dot.move_to([0.42 if x_from > 0 else -0.42, 0.12, 0])
            return Group(path, dot)
        trails = Group(glow_ellipse(9.5, 5.2, (240, 180, 41), 34)
                       .move_to([0, 0.75, 0]),
                       trail(3.35, TEAL), trail(-3.35, GOLD))
        # helium6-B: precise wording, two balanced lines per side
        # so the longer phrases stay large. Right: al-Darraji is
        # one of the founders of «خدمات» and in its leadership;
        # left: the portfolio was allocated to a bloc. Neither
        # alone proves quota-sharing -- the question stays open.
        def _lab(lines, color, x, size=56):
            mob = VGroup(*[big(t, size=size, color=color) for t in lines])
            mob.arrange(DOWN, buff=0.10)
            fit(mob, 5.35).move_to([x, 1.48, 0])
            bg = RoundedRectangle(
                corner_radius=0.16, width=mob.width + 0.62,
                height=mob.height + 0.44, fill_color=C.BG,
                fill_opacity=0.84, stroke_color=color, stroke_width=2.5,
                stroke_opacity=0.60).move_to(mob.get_center())
            return Group(bg, mob)
        # F2: guillemets swapped in the logical string so they render
        # opening-right / closing-left round the word in RTL
        line1 = _lab(("أحد مؤسسي »خدمات«", "وعضو قيادتها"), TEAL, 3.42)
        line2 = _lab(("تخصيص الحقيبة", "لكتلة"), GOLD, -3.42, size=49)
        verdict = big("تُبقي السؤال مشروعاً", size=76, color=CREAM)
        fit(verdict, 6.4).move_to([0, 3.02, 0])
        cine(self, plate_mob,
             [(trails, "fade", "s41.thread_r"),
              (line1, "up", "s41.right"), (line2, "up", "s41.left"),
              (verdict, "zoom", "s41.verdict")])

class S42VoteFirstMinister(Scene):
    """dec25: a calmer, darker, desaturated chamber; the minister's
    name is the hero. Ghost gavel and check seal deleted."""
    def construct(self):
        plate_mob = plate2("seats.jpg", focus=(0.5, 0.38), darken=0.52,
                           tint=0.34, sat=0.48,
                           scrims=(("top", 0.68, 0.44), ("bottom", 0.74, 0.46)),
                           glow=(0.5, 0.45, (240, 180, 41), 44))
        vote = VGroup(big("تصويت البرلمان", size=56, color=CREAM),
                      big("15 تشرين الأول 2026", size=46, color=GOLD))
        vote.arrange(DOWN, buff=0.14)
        fit(vote, 5.5).move_to([3.40, 2.92, 0])
        minister = big("محمد الدراجي", size=158, color=GOLD)
        fit(minister, 9.3).move_to([0.45, 0.45, 0])
        first = big("أول وزير", size=68, color=CREAM).move_to([0.45, -1.15, 0])
        cine(self, plate_mob,
             [(glow_ellipse(10.5, 4.6, (240, 180, 41), 58).move_to([0.55, 0.1, 0]),
               "fade", "s42.box"),
              (vote, "right", "s42.vote"),
              (minister, "zoom", "s42.minister"),
              (first, "up", "s42.minister")])


class S43CvMinistries(Scene):
    """dec25: al-Darraji's portrait is the hero on one side and three
    clean vertical stations stand on the other; the three glued
    photographs and the apple are deleted."""
    def construct(self):
        plate_mob = plate2("baghdad_medical.jpg", focus=(0.5, 0.45),
                           darken=0.46, tint=0.36, sat=0.85, blur=2,
                           scrims=(("left", 0.80, 0.56), ("bottom", 0.62, 0.38),
                                   ("top", 0.55, 0.34)),
                           glow=(0.78, 0.42, (240, 180, 41), 40))
        portrait = clean_photo("darraji.png", 4.7, 5.7, focus=(0.5, 0.42))
        portrait.move_to([4.35, -0.25, 0])
        name = big("سيرة محمد الدراجي", size=56, color=GOLD)
        fit(name, 5.2).move_to([-2.15, 3.28, 0])
        rail = Line([1.30, 2.25, 0], [1.30, -2.25, 0], color=GOLD,
                    stroke_width=5, stroke_opacity=0.8)
        stations = [("ماجستير إدارة مشاريع هندسية", "2001", TEAL, 1.85,
                     "s43.masters"),
                    ("وزير الإعمار", "2010–2014", GOLD, 0.0, "s43.reconstruction"),
                    ("وزير الصناعة", "2015–2016", CORAL, -1.85, "s43.industry")]
        items = [(portrait, "slide_l", "s43.masters"),
                 (rail, "create", "s43.masters")]
        for what, when, color, y, cue in stations:
            dot = Group(glow_mob((240, 180, 41), 0.95, 120),
                         Dot(radius=0.12, color=color)).move_to([1.30, y, 0])
            what_mob = big(what, size=56, color=CREAM)
            if cue == "s43.masters":
                # helium6-B: the degree in full, two lines --
                # إدارة مشاريع هندسية بتقنية المعلومات (script),
                # never the vague «ماجستير تقنية». Year rides
                # the second line so the station stays compact.
                masters = big("ماجستير إدارة مشاريع هندسية", size=50,
                              color=CREAM)
                row = VGroup(
                    masters,
                    rtl_row(big("بتقنية المعلومات", size=50, color=CREAM),
                            bignum(when, size=54, color=color),
                            buff=0.30),
                    # helium7-B: attribution beside the degree,
                    # script «حسب ملف الترشيح»
                    big("حسب ملف الترشيح", size=40, color=color))
                row.arrange(DOWN, buff=0.10, aligned_edge=RIGHT)
            else:
                row = VGroup(what_mob,
                             bignum(when, size=54, color=color))
                row.arrange(DOWN, buff=0.12, aligned_edge=RIGHT)
            fit(row, 7.0)
            row.shift([0.85 - row.get_right()[0], y - row.get_center()[1], 0])
            items += [(dot, "grow", cue), (row, "right", cue)]
        items.append((name, "up", "s43.name"))
        cine(self, plate_mob, items)


class S44CvVerdict(Scene):
    """helium6-B radical rebalance: the two posts are the hero --
    two tall, full cards filling the lower half with large type
    and a multicolour support icon each; the question block sits
    compact on top with the ؟ as an accent, not a void-filling
    giant. Script: IT background EXISTS; leading a transformation
    of this size, and the technical team with him, stay open
    questions. The 2021 appointment was annulled by the court on
    a challenge that the decision breached the body's law
    conditions -- the court's act, no personal judgment."""
    def construct(self):
        # helium13-D: repeated server racks replaced by the
        # licensed steel-works photo already documented for S44
        # (steel.jpg, CC BY 4.0, SOURCES-ch05_07) -- industry,
        # not another datacentre.
        plate_mob = plate2("steel.jpg", focus=(0.5, 0.42),
                           darken=0.46, tint=0.30, sat=0.70, blur=1.6,
                           scrims=(("left", 0.62, 0.48), ("right", 0.62, 0.48),
                                   ("bottom", 0.70, 0.42), ("top", 0.80, 0.46)),
                           glow=(0.5, 0.30, (240, 180, 41), 26))

        def post_card(x, color, icon_name, title, years, sub_lines):
            card = RoundedRectangle(
                corner_radius=0.22, width=6.05, height=3.05,
                fill_color=C.BG, fill_opacity=0.88,
                stroke_color=color, stroke_width=4,
                stroke_opacity=0.85).move_to([x, -1.62, 0])
            body = VGroup(
                rtl_row(big(title, size=66, color=color),
                        deep_icon(icon_name, color, height=0.92),
                        buff=0.34),
                bignum(years, size=66, color=CREAM),
                *[big(t, size=46, color=CREAM) for t in sub_lines])
            body.arrange(DOWN, buff=0.20)
            # F2: 5.45 in a 6.05 card left the widest line
            # (لمخالفة…) touching the border; 5.00 = real padding
            fit(body, 5.00).move_to(card.get_center())
            return Group(card, body)

        # right, first spoken: military manufacturing authority
        post1 = post_card(3.28, CORAL, "gear-fill", "التصنيع الحربي",
                          "2021–2022",
                          ("أُلغي التعيين بطعنٍ",
                           "لمخالفة شروط قانون الهيئة"))
        # left: technical adviser to the PM
        post2 = post_card(-3.28, TEAL, "person-fill-gear",
                          "مستشار السوداني", "2022–2025",
                          ("مستشار فني", "لرئيس الوزراء"))
        label = VGroup(
            big("عنده خلفية تقنية", size=60, color=TEAL),
            big("تكفي لقيادة التحول؟", size=64, color=CREAM),
            big("وشنو الفريق الفني وياه؟", size=48, color=GOLD))
        label.arrange(DOWN, buff=0.14)
        fit(label, 9.8).move_to([0, 2.02, 0])
        # helium9-B: the bright server rack behind «عنده»
        # washed out the teal line -- a feathered indigo pool
        # behind the whole question block restores contrast
        # (the plate glow alone was the problem, not the type).
        label_pool = Group(
            glow_ellipse(13.2, 5.8, (18, 0, 43), 252)
            .move_to([0, 2.35, 0]),
            glow_ellipse(11.4, 4.4, (18, 0, 43), 250)
            .move_to([0, 2.55, 0]))
        cine(self, plate_mob,
             [(post1, "up", "s44.military"),
              (post2, "up", "s44.adviser"),
              (label_pool, "fade", "s44.digital"),
              (label, "zoom", "s44.digital")])
