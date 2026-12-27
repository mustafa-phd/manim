"""Chapter 14 (S111-S124) — the three practical tests, verdict & YouTube end-bridge."""

from manim import DOWN, LEFT, RIGHT, UP, Circle, DashedVMobject, Dot, Group, Line, Rectangle, Scene, VGroup

from pipeline.common import (CORAL, GOLD, HEADLINE_MAX_WIDTH, SKY, TEAL, VIOLET,
                    arabic_question, clamp_safe, converge_arrow, divider, fit,
                    frame_3d_safe, headline, icon, institutional_plaque_3d,
                    label_plate, load_icon, rtl_row, secondary_lines)
from components.charts import rtl_timeline_3d
from components.shot_helpers import (CH11_PLATES,
                                     cine_linear as _cine_linear,
                                     shot_big as big, shot_bignum as bignum)
from pipeline.theme import C, EASE

CREAM = C.CREAM
photo_card = CH11_PLATES.photo_card_framed


def _lock_2d_hud(scene, *mobs):
    """Keep 2D background plates and Arabic HUD text flat/fixed-in-frame during 3D camera moves."""
    if not getattr(scene, "animate_mode", False):
        return
    prev = getattr(scene, "_shot_fixed_hud", ())
    if prev and hasattr(scene, "remove_fixed_in_frame_mobjects"):
        scene.remove_fixed_in_frame_mobjects(*prev)
    valid = [m for m in mobs if m is not None]
    scene._shot_fixed_hud = tuple(valid)
    if valid and hasattr(scene, "register_fixed_hud"):
        scene.register_fixed_hud(*valid)


def cine(scene, plate_mob, head, steps, **kw):
    """Wrap `cine_linear` and lock 2D plate + Arabic headline HUD flat in frame."""
    _cine_linear(scene, plate_mob, head, steps, **kw)
    _lock_2d_hud(scene, plate_mob, head)


def _bridge_word_timestamps(scene, text: str, run_time: float):
    """Build per-word (start, end) windows from S124 cue alignment when available."""
    cue_times = getattr(scene, "cue_times", None) or {}
    words = [w for w in str(text).split() if w]
    if not words or not any(k.startswith("s124.") for k in cue_times):
        return None
    span = max(0.35, float(run_time))
    weights = [max(1, len(w)) for w in words]
    total_w = float(sum(weights))
    windows, acc = [], 0.0
    for wt in weights:
        s0 = span * (acc / total_w)
        acc += wt
        s1 = span * (acc / total_w)
        windows.append((round(s0, 4), round(s1, 4)))
    return windows


class S111ThreeTests(Scene):
    """Three framed real-photo panels paired with 3D numbered test plaques."""
    def construct(self):
        p = CH11_PLATES.plate(
            "s111_three_practical_tests.jpg", darken=0.4, tint=0.44,
            scrims=(("top", 0.92, 0.44), ("bottom", 0.92, 0.52)),
            z_index=-10,
        )
        panels = []
        for name, focal, color, number, text, ic_name in [
            ("s111_test_transparent_account.jpg", (0.36, 0.42), GOLD, "1", "حساب شفاف", "calculator-fill"),
            ("s111_test_law_transparency.jpg", (0.5, 0.45), TEAL, "2", "قانون وشفافية", "file-earmark-text-fill"),
            ("pexels_6282081.jpg", (0.58, 0.55), VIOLET, "3", "معاملة بالموبايل", "phone-fill"),
        ]:
            card = photo_card(name, 3.45, 3.25, focal=focal, border=color)
            badge_3d = institutional_plaque_3d(
                text,
                value_text=number,
                icon_name=ic_name,
                width=3.35,
                height=1.32,
                depth=0.26,
                accent=color,
                title_size=40,
                value_size=48,
                tilt_deg=(8, -8),
            )
            frame_3d_safe(badge_3d)
            ic_badge = load_icon(ic_name, pack="bootstrap", color=color, height=0.44)
            panels.append(Group(ic_badge, card, badge_3d).arrange(DOWN, buff=0.18))

        row = Group(*reversed(panels)).arrange(RIGHT, buff=0.42)
        fit(row, HEADLINE_MAX_WIDTH + 0.6)
        row.to_edge(DOWN, buff=0.62)
        clamp_safe(row)
        cine(self, p, headline("ثلاثة اختبارات", size=74),
             [(pn, "rise") for pn in panels])


class S112FeasibilityStudy(Scene):
    """Two real document photos flanking ؟ above a canonical demands strip."""
    def construct(self):
        p = CH11_PLATES.plate(
            "archive.jpg", darken=0.42, tint=0.46, blur=5, focus=(0.5, 0.45),
            scrims=(("top", 0.92, 0.44), ("bottom", 0.94, 0.52)),
            z_index=-10,
        )
        card_r = photo_card("s112_draft_law_signing.jpg", 4.35, 3.15,
                            focal=(0.55, 0.45), border=TEAL, darken=0.7, tint=0.36)
        lab_r = fit(
            rtl_row(big("دراسة منقولة", size=48, color=CREAM),
                    bignum("133", size=62, color=TEAL),
                    big("صفحة", size=48, color=CREAM), buff=0.30),
            4.6,
        )
        right_doc = Group(card_r, lab_r).arrange(DOWN, buff=0.28)

        card_l = photo_card("s112_feasibility_133_pages.jpg", 4.35, 3.15,
                            focal=(0.22, 0.5), border=CORAL, darken=0.68, tint=0.34)
        lab_l = fit(
            rtl_row(big("دراسة جدوى حزيران", size=48, color=CREAM),
                    bignum("2026", size=62, color=CORAL), buff=0.30),
            4.6,
        )
        left_doc = Group(card_l, lab_l).arrange(DOWN, buff=0.28)

        q = arabic_question(size=220, color=GOLD)
        docs_row = Group(left_doc, q, right_doc).arrange(RIGHT, buff=0.42)

        demands_t = fit(
            rtl_row(
                big("دليل التقدم:", size=56, color=GOLD),
                big("مصدر الوعد وبدايته", size=56, color=CREAM),
                big("·", size=56, color=GOLD),
                big("مسودة القانون", size=56, color=CREAM),
                big("·", size=56, color=GOLD),
                big("الكلفة والميزانية", size=56, color=CREAM),
                buff=0.32,
            ),
            HEADLINE_MAX_WIDTH + 0.2,
        )
        demands = label_plate(
            demands_t, GOLD, pad_x=0.36, pad_y=0.24, fill=C.BG,
            opacity=0.94, radius=0.26, stroke_width=3.5,
        )
        layout = Group(docs_row, demands).arrange(DOWN, buff=0.42)
        fit(layout, HEADLINE_MAX_WIDTH + 0.8)
        layout.to_edge(DOWN, buff=0.62)
        clamp_safe(layout)
        cine(self, p, headline("الدراسة والجدوى: وثيقتان؟", size=68),
             [(right_doc, "rise"), (left_doc, "rise"), (q, "pop"), (demands, "rise")])


class S113DraftDeadline(Scene):
    """Reported three-month promise alone — political promise, not binding deadline."""
    def construct(self):
        p = CH11_PLATES.plate(
            "s113_draft_three_month_deadline.jpg", darken=0.58, tint=0.34,
            focus=(0.62, 0.45), blur=8,
            scrims=(("top", 0.9, 0.42), ("bottom", 0.9, 0.48),
                    ("right", 0.75, 0.55)),
            z_index=-10,
        )
        hero = fit(
            VGroup(
                rtl_row(bignum("3", size=230, color=GOLD),
                        big("أشهر", size=84, color=GOLD), buff=0.4),
                big("وعد منقول… بلا بداية ثابتة", size=58, color=CREAM),
                big("مو موعد قانوني ملزم", size=54, color=CORAL),
            ).arrange(DOWN, buff=0.45),
            8.6,
        )
        hero.to_edge(DOWN, buff=0.62)
        clamp_safe(hero)
        cine(self, p, headline("مهلة الثلاثة أشهر", size=64), [(hero, "rise")])


class S114HundredDayPlan(Scene):
    """Conditional 100-day plan as a 3D RTL timeline above a 3D institutional plaque."""
    def construct(self):
        p = CH11_PLATES.plate(
            "s114_hundred_day_plan.jpg", darken=0.42, tint=0.4,
            scrims=(("top", 0.92, 0.5), ("bottom", 0.95, 0.68)),
            z_index=-10,
        )
        tl = rtl_timeline_3d(
            milestones=[
                ("18 تشرين الثاني 2026", "إعلان الخطة", GOLD),
                ("100 يوم", "إذا انحسبت من إعلانها", CORAL),
                ("أواخر شباط 2027", "موعد النهاية المشروط", SKY),
            ],
            width=9.8,
            depth=0.22,
            tilt_deg=(10, -8),
        )
        frame_3d_safe(tl)
        fit(tl, HEADLINE_MAX_WIDTH)
        plan = institutional_plaque_3d(
            title="خطة 100 يوم",
            subtitle="مشروطة ببداية معلنة ونتائج قابلة للقياس",
            icon_name="calendar-check-fill",
            width=7.6,
            height=1.75,
            depth=0.28,
            accent=SKY,
            body_color=C.SURFACE_DEEP,
            title_size=50,
            subtitle_size=34,
            tilt_deg=(8, -8),
        )
        frame_3d_safe(plan)
        stack = Group(tl, plan).arrange(DOWN, buff=0.45)
        stack.to_edge(DOWN, buff=0.62)
        clamp_safe(stack)
        head114 = rtl_row(
            big("خطة", size=70, color=C.TEXT),
            bignum("100", size=92, color=C.TEXT),
            big("يوم وحدها", size=70, color=C.TEXT),
            buff=0.36,
        )
        cine(self, p, head114, [(tl, "grow"), (plan, "rise")],
             head_x=1.0, head_max_width=9.2)


class S115DraftMustSettle(Scene):
    """Real draft photo centered with four authority plaques converging via Arrow."""
    def construct(self):
        p = CH11_PLATES.plate(
            "s115_draft_must_settle_powers.jpg", darken=0.42, tint=0.46,
            blur=2, focus=(0.5, 0.45),
            scrims=(("top", 0.92, 0.44), ("bottom", 0.92, 0.5)),
            z_index=-10,
        )
        centre = big("القانون لازم يحسم", size=70, color=GOLD)
        card = photo_card("s115_legal_mandate_signing.jpg", 4.5, 3.35,
                          focal=(0.55, 0.45), border=GOLD)
        center_col = Group(centre, card).arrange(DOWN, buff=0.38)

        def _auth_plate(color, text):
            lab = fit(big(text, size=40, color=color), 2.85)
            return label_plate(
                lab, color, pad_x=0.28, pad_y=0.18, fill=C.SURFACE_DEEP,
                opacity=0.85, radius=0.16, stroke_width=3,
            )

        p_comms = _auth_plate(SKY, "الاتصالات")
        p_cbi = _auth_plate(TEAL, "البنك المركزي")
        p_cmc = _auth_plate(VIOLET, "الإعلام والاتصالات")
        p_krg = _auth_plate(GOLD, "الإقليم")

        right_col = Group(p_comms, p_cbi).arrange(DOWN, buff=1.55)
        left_col = Group(p_cmc, p_krg).arrange(DOWN, buff=1.55)
        layout = Group(left_col, center_col, right_col).arrange(RIGHT, buff=0.65)
        fit(layout, HEADLINE_MAX_WIDTH + 0.8)
        layout.to_edge(DOWN, buff=0.62)
        clamp_safe(layout)

        frame_mob = card.submobjects[-1]
        names = [
            Group(converge_arrow(plq, frame_mob, col, plq.get_center()[1]), plq)
            for plq, col in (
                (p_comms, SKY), (p_cmc, VIOLET), (p_cbi, TEAL), (p_krg, GOLD),
            )
        ]
        cine(self, p, headline("الصلاحيات مو محسومة", size=66),
             [(centre, "grow"), (card, "rise")] + [(n, "rise") for n in names])


class S116DataAndResearchers(Scene):
    """Reader hero right; three legal protection lines stacked relationally left."""
    def construct(self):
        p = CH11_PLATES.bleed(
            "pexels_17155842.jpg", side="right", frac=0.56,
            darken=0.94, tint=0.08, focus=(0.64, 0.5), z_index=-10,
        )
        rows = [
            big(t, size=58, color=c)
            for t, c in [
                ("بيانات المواطنين", TEAL),
                ("بيانات حساسة", CORAL),
                ("حقوق الباحثين", GOLD),
            ]
        ]
        group = fit(VGroup(*rows).arrange(DOWN, buff=0.95, aligned_edge=RIGHT), 5.5)
        group.to_corner(DOWN + LEFT, buff=0.85)
        clamp_safe(group)
        from pipeline.arabic_text import ar as _ar
        head = VGroup(_ar("حماية بنص قانوني", size=54, color=C.TEXT))
        cine(self, p, head, [(r, "rise") for r in rows],
             head_x=-2.6, head_max_width=5.0)


class S117PrepareNotPublish(Scene):
    """Two parallel RTL verification paths separated by a vertical divider."""
    def construct(self):
        p = CH11_PLATES.plate(
            "s117_prepare_not_publish.jpg", darken=0.5, tint=0.38, blur=3,
            focus=(0.5, 0.45),
            scrims=(("top", 0.94, 0.46), ("bottom", 0.94, 0.54),
                    ("left", 0.8, 0.52), ("right", 0.8, 0.52)),
            z_index=-10,
        )

        def path(icon_name, color, condition, verdict):
            cond = VGroup(*[big(t, size=60, color=CREAM) for t in condition]).arrange(DOWN, buff=0.18)
            verd = label_plate(
                big(verdict, size=64, color=color), color,
                pad_x=0.45, pad_y=0.21, fill=C.SHADOW, opacity=0.92,
                radius=0.16, stroke_width=2.5,
            )
            col = Group(
                icon(icon_name, color, 1.22),
                cond,
                icon("arrow-down", color, 0.78),
                verd,
            ).arrange(DOWN, buff=0.36)
            return fit(col, 5.2)

        right_path = path("megaphone-fill", TEAL, ["لا إعلان", "عن إعدادها"], "جواب بحد ذاته")
        left_path = path("eye-slash-fill", CORAL, ["انكتبت", "بلا نشر"], "نقص شفافية")
        vdiv = Line([0, 2.2, 0], [0, -2.2, 0], color=CREAM, stroke_width=3, stroke_opacity=0.45)

        layout = Group(left_path, vdiv, right_path).arrange(RIGHT, buff=0.55)
        fit(layout, HEADLINE_MAX_WIDTH + 0.6)
        layout.to_edge(DOWN, buff=0.62)
        clamp_safe(layout)
        cine(self, p, headline("المسودة: وين الدليل؟", size=64),
             [(right_path, "rise"), (vdiv, "fade"), (left_path, "rise")])


class S117bHundredDayRequirements(Scene):
    """100-day plan requirements in an RTL icon-arrow sequence."""
    def construct(self):
        p = CH11_PLATES.plate(
            "s117b_hundred_day_requirements.jpg", darken=0.66, tint=0.32,
            focus=(0.5, 0.55), sat=1.2,
            scrims=(("top", 0.92, 0.44), ("bottom", 0.92, 0.52)),
            z_index=-10,
        )
        lower_lab = fit(
            rtl_row(big("متطلبات خطة", size=56, color=SKY),
                    bignum("100", size=76, color=SKY),
                    big("يوم", size=56, color=SKY), buff=0.3),
            7.2,
        )
        nodes = []
        for name, color, text in [
            ("calendar-check-fill", TEAL, "إعلان|البداية"),
            ("flag-fill", GOLD, "إعلان|النهاية"),
            ("box-seam-fill", VIOLET, "شنو يخلص|بيها"),
        ]:
            lab = VGroup(*[big(t, size=50, color=CREAM) for t in text.split("|")]).arrange(DOWN, buff=0.14)
            nodes.append(fit(VGroup(icon(name, color, 1.40), lab).arrange(DOWN, buff=0.30), 3.6))

        arrows = [icon("arrow-left", SKY, 0.80) for _ in range(2)]
        seq = rtl_row(nodes[0], arrows[0], nodes[1], arrows[1], nodes[2], buff=0.35)
        ask = fit(big("بالضبط؟", size=60, color=GOLD), 3.6)

        layout = Group(lower_lab, seq).arrange(DOWN, buff=0.55)
        fit(layout, HEADLINE_MAX_WIDTH + 0.6)
        layout.to_edge(DOWN, buff=0.62)
        ask.next_to(nodes[2], DOWN, buff=0.30)
        clamp_safe(Group(layout, ask))
        cine(self, p, headline("شنو المطلوب؟", size=64),
             [(lower_lab, "rise"), (nodes[0], "pop"),
              (arrows[0], "fade"), (nodes[1], "pop"),
              (arrows[1], "fade"), (nodes[2], "pop"), (ask, "rise")])


class S118TransparentAccount(Scene):
    """$150M dollar-bundles card left paired with two separated question zones right."""
    def construct(self):
        p = CH11_PLATES.plate(
            "s118_transparent_savings_audit.jpg", darken=0.52, tint=0.42, blur=6,
            focus=(0.5, 0.45),
            scrims=(("top", 0.92, 0.46), ("bottom", 0.92, 0.52),
                    ("right", 0.86, 0.6)),
            z_index=-10,
        )
        card_w, photo_h, label_h = 5.2, 3.55, 1.55
        hero_card = photo_card(
            "s118_savings_150m_dollars.jpg", card_w, photo_h,
            focal=(0.5, 0.42), border=GOLD, darken=0.98,
        )
        label_zone = Rectangle(
            width=card_w, height=label_h, fill_color=C.SURFACE_DEEP,
            fill_opacity=1, stroke_color=GOLD, stroke_width=3.5, stroke_opacity=0.95,
        )
        label_zone.next_to(hero_card[1], DOWN, buff=0)
        gold_rule = divider(color=GOLD, width=card_w, stroke_width=6, opacity=1.0)
        gold_rule.align_to(label_zone, UP)
        hero_text = fit(
            rtl_row(bignum("150", size=122, color=GOLD),
                    big("مليون دولار", size=62, color=CREAM), buff=0.34),
            4.7,
        )
        hero_text.shift(label_zone.get_center() - hero_text.get_center())
        hero = Group(hero_card, label_zone, gold_rule, hero_text)

        definition_t = fit(
            VGroup(
                big("تعريف مكتوب للثانية بعد النفط", size=52, color=GOLD),
                big("وسنة هدف؟", size=52, color=C.TEAL_LIGHT),
            ).arrange(DOWN, buff=0.22, aligned_edge=RIGHT),
            5.8,
        )
        def_group = label_plate(
            definition_t, GOLD, pad_x=0.36, pad_y=0.24, fill=C.SURFACE,
            opacity=0.94, radius=0.20, stroke_width=3.5,
        )
        rule = divider(color=CREAM, width=6.0, stroke_width=5, opacity=0.8)
        badge_t = fit(big("بلا مدة ولا منهجية", size=60, color=C.SURFACE_DEEP), 5.6)
        badge_grp = label_plate(
            badge_t, CREAM, pad_x=0.36, pad_y=0.22, fill=GOLD,
            opacity=1.0, radius=0.24, stroke_width=3,
        )
        questions = fit(
            VGroup(
                big("توفير سنوي لو مرة وحدة؟", size=58, color=CREAM),
                big("وين خط الأساس والمنهجية؟", size=58, color=C.TEAL_LIGHT),
            ).arrange(DOWN, buff=0.45, aligned_edge=RIGHT),
            5.9,
        )
        right_col = Group(def_group, rule, badge_grp, questions).arrange(DOWN, buff=0.34)

        layout = Group(hero, right_col).arrange(RIGHT, buff=0.58)
        fit(layout, HEADLINE_MAX_WIDTH + 0.8)
        layout.to_edge(DOWN, buff=0.62)
        clamp_safe(layout)
        cine(self, p, headline("اختبار الحساب", size=66),
             [(hero, "grow"), (def_group, "rise"),
              (Group(rule, badge_grp), "pop"), (questions, "rise")],
             head_x=2.9, head_max_width=6.8)


class S119RealTransaction(Scene):
    """Three numbered 3D test steps stacked relationally right over phone plate."""
    def construct(self):
        p = CH11_PLATES.plate(
            "pexels_5807811.jpg", darken=0.64, tint=0.32,
            focus=(0.58, 0.5), sat=1.1, blur=7,
            scrims=(("top", 0.95, 0.5), ("bottom", 0.9, 0.5),
                    ("right", 0.94, 0.62), ("left", 0.45, 0.45)),
            z_index=-10,
        )
        steps = []
        for number, name, color, text in [
            ("1", "chat-dots-fill", GOLD, "نختارها من تعليقاتكم"),
            ("2", "megaphone-fill", SKY, "نعلنها قبل الاختبار"),
            ("3", "phone-fill", TEAL, "تخلص من الموبايل بلا ورق"),
        ]:
            plq = institutional_plaque_3d(
                title=text,
                value_text=number,
                icon_name=name,
                width=5.65,
                height=1.42,
                depth=0.28,
                accent=color,
                body_color=C.SURFACE_DEEP,
                title_size=40,
                value_size=48,
                tilt_deg=(7, -9),
            )
            frame_3d_safe(plq)
            steps.append(plq)
        stack = Group(*steps).arrange(DOWN, buff=0.34)
        stack.to_corner(DOWN + RIGHT, buff=0.85)
        clamp_safe(stack)
        cine(self, p, headline("اختبار واحد يكفي", size=70),
             [(r, "rise") for r in steps],
             head_x=1.6, head_max_width=8.6)


class S120CommentsQuestion(Scene):
    """Closing comments question stacked relationally left over bound paper files."""
    def construct(self):
        p = CH11_PLATES.bleed(
            "extra-sources/"
            "s02-s08-paper-bundles-bound-string-pexels-bozo-gunjajevic.jpg",
            side="right", frac=0.47, darken=0.95, tint=0.1,
            focus=(0.55, 0.5), z_index=-10,
        )
        question = fit(
            VGroup(
                big("شنو أكثر معاملة", size=84, color=GOLD),
                big("حكومية تعبّتكم؟", size=84, color=GOLD),
            ).arrange(DOWN, buff=0.3, aligned_edge=RIGHT),
            6.2,
        )
        answer = fit(
            rtl_row(icon("chat-dots-fill", SKY, 1.05),
                    big("گولولنا بالتعليقات", size=60, color=CREAM), buff=0.4),
            6.0,
        )
        promise = fit(big("هي اللي نختبرها گدامكم", size=62, color=TEAL), 6.2)
        col = Group(question, answer, promise).arrange(DOWN, buff=0.62, aligned_edge=RIGHT)
        col.to_corner(DOWN + LEFT, buff=0.85)
        clamp_safe(col)
        cine(self, p, headline("سؤال التعليقات", size=70),
             [(question, "write"), (answer, "rise"), (promise, "rise")],
             head_x=-2.15, head_max_width=5.6)


class S121SubscribeReturn(Scene):
    """RTL follow-up timeline from mid-January 2027 to late February."""
    def construct(self):
        p = CH11_PLATES.plate(
            "s121_subscribe_january_return.jpg", darken=0.52, tint=0.38,
            focus=(0.5, 0.55), sat=1.15,
            scrims=(("top", 0.94, 0.5), ("bottom", 0.92, 0.52),
                    ("left", 0.78, 0.55)),
            z_index=-10,
        )

        def _node(color):
            return VGroup(
                Circle(radius=0.42, fill_color=C.SURFACE_DEEP, fill_opacity=0.95,
                       stroke_color=color, stroke_width=8),
                Dot(radius=0.15, color=color),
            )

        node_jan = _node(GOLD)
        node_feb = _node(SKY)
        traveller = VGroup(
            Circle(radius=0.28, fill_color=TEAL, fill_opacity=0.35, stroke_width=0),
            Dot(radius=0.14, color=C.TEAL_LIGHT),
        )
        progress = Line(RIGHT * 1.4, LEFT * 1.4, color=GOLD, stroke_width=9)
        remainder = DashedVMobject(
            Line(RIGHT * 1.4, LEFT * 1.4, color=SKY, stroke_width=7, stroke_opacity=0.85),
            num_dashes=14,
        )
        arrow = icon("arrow-left", GOLD, 0.78)
        rail_row = rtl_row(node_jan, progress, traveller, remainder, node_feb, arrow, buff=0.05)

        date_line = fit(
            VGroup(
                big("نرجع بمنتصف", size=54, color=CREAM),
                rtl_row(big("كانون الثاني", size=54, color=CREAM),
                        bignum("2027", size=72, color=GOLD), buff=0.34),
            ).arrange(DOWN, buff=0.24),
            5.0,
        )
        sub = fit(
            VGroup(
                big("نتابع تقدّم", size=52, color=C.TEAL_LIGHT),
                big("خطة المية يوم", size=52, color=C.TEAL_LIGHT),
            ).arrange(DOWN, buff=0.24),
            5.2,
        )
        pill_inner = fit(
            VGroup(
                big("الخطة تنتهي", size=50, color=C.GOLD_LIGHT),
                big("أواخر شباط", size=50, color=C.GOLD_LIGHT),
                rtl_row(big("إذا انحسبت", size=44, color=C.CORAL_LIGHT),
                        big("من إعلانها", size=44, color=C.CORAL_LIGHT), buff=0.22),
            ).arrange(DOWN, buff=0.18),
            4.2,
        )
        pill = label_plate(
            pill_inner, C.CORAL_LIGHT, pad_x=0.38, pad_y=0.20,
            fill=C.SHADOW, opacity=0.88, radius=0.16, stroke_width=2.5,
        )
        small = fit(
            VGroup(
                big("والمسودة والموازنة", size=48, color=CREAM),
                big("بالأرقام المنشورة وقتها", size=48, color=CREAM),
            ).arrange(DOWN, buff=0.24),
            5.2,
        )

        top_row = Group(pill, date_line).arrange(RIGHT, buff=1.2)
        bot_row = rtl_row(sub, small, buff=1.2)
        layout = Group(top_row, rail_row, bot_row).arrange(DOWN, buff=0.36)
        fit(layout, HEADLINE_MAX_WIDTH + 0.6)
        layout.to_edge(DOWN, buff=0.62)
        clamp_safe(layout)
        cine(self, p, headline("موعد المتابعة", size=70),
             [(Group(node_jan, date_line), "rise"),
              (Group(progress, traveller, sub), "rise"),
              (Group(remainder, arrow, node_feb, pill), "rise"),
              (small, "pop")])


class S121aBudgetVotePostponed(Scene):
    """Dated update timeline: Saturday 26 Dec -> Tuesday 29 Dec 2026."""
    def construct(self):
        p = CH11_PLATES.plate(
            "s121a_budget_vote_postponed.jpg", darken=0.52, tint=0.4,
            focus=(0.5, 0.45),
            scrims=(("top", 0.94, 0.46), ("bottom", 0.94, 0.54)),
            z_index=-10,
        )
        sat = fit(
            VGroup(
                rtl_row(big("السبت", size=56, color=CORAL),
                        bignum("26", size=92, color=CORAL), buff=0.32),
                big("كانون الأول", size=48, color=CREAM),
            ).arrange(DOWN, buff=0.24),
            4.5,
        )
        tue_inner = fit(
            VGroup(
                rtl_row(big("الثلاثاء", size=62, color=GOLD),
                        bignum("29", size=104, color=GOLD), buff=0.32),
                rtl_row(big("كانون الأول", size=54, color=CREAM),
                        bignum("2026", size=70, color=GOLD), buff=0.30),
            ).arrange(DOWN, buff=0.24),
            4.6,
        )
        tue = label_plate(
            tue_inner, GOLD, pad_x=0.40, pad_y=0.24, fill=C.SHADOW,
            opacity=0.88, radius=0.16, stroke_width=2.5,
        )
        dates_row = Group(tue, sat).arrange(RIGHT, buff=1.55)

        dot_r = Circle(radius=0.24, fill_color=CORAL, fill_opacity=1,
                       stroke_color=CREAM, stroke_width=4)
        dot_l = Circle(radius=0.24, fill_color=GOLD, fill_opacity=1,
                       stroke_color=CREAM, stroke_width=4)
        arrow = icon("arrow-left", GOLD, 0.90)
        line = Line(RIGHT * 4.8, LEFT * 4.8, color=CREAM, stroke_width=6, stroke_opacity=0.85)
        dot_r.align_to(line, RIGHT).shift(LEFT * 0.9)
        dot_l.align_to(line, LEFT).shift(RIGHT * 0.9)
        rail = Group(line, dot_r, arrow, dot_l)

        chip = label_plate(
            big("تحديث", size=40, color=GOLD), GOLD,
            pad_x=0.45, pad_y=0.12, fill=C.SHADOW, opacity=0.92,
            radius=0.16, stroke_width=2.5,
        )
        verdict = fit(
            rtl_row(
                big("موازنة", size=60, color=CREAM),
                bignum("2027", size=80, color=GOLD),
                big("لم يُصوَّت عليها بعد لحد التسجيل", size=60, color=CORAL),
                buff=0.34,
            ),
            HEADLINE_MAX_WIDTH + 0.4,
        )

        layout = Group(dates_row, rail, chip, verdict).arrange(DOWN, buff=0.36)
        fit(layout, HEADLINE_MAX_WIDTH + 0.6)
        layout.to_edge(DOWN, buff=0.62)
        clamp_safe(layout)
        cine(self, p, headline("تأجّل التصويت إلى الثلاثاء", size=68),
             [(chip, "pop"), (line, "create"),
              (Group(sat, dot_r), "rise"), (arrow, "fade"),
              (Group(tue, dot_l), "pop"), (verdict, "rise")])


class S121bWhoPaysWhoBenefits(Scene):
    """Closing verdict: who pays vs who benefits as 3D institutional plaques."""
    def construct(self):
        p = CH11_PLATES.plate(
            "s121b_who_pays_who_benefits.jpg", darken=0.68, tint=0.34,
            focus=(0.5, 0.5), sat=1.15,
            scrims=(("top", 0.92, 0.44), ("bottom", 0.92, 0.52)),
            z_index=-10,
        )
        pays = institutional_plaque_3d(
            title="منو يدفع؟",
            value_text="أنت",
            icon_name="wallet-fill",
            width=4.65,
            height=2.35,
            depth=0.32,
            accent=CORAL,
            body_color=C.SURFACE_DEEP,
            title_size=46,
            value_size=56,
            tilt_deg=(8, -9),
        )
        frame_3d_safe(pays)
        benefits = institutional_plaque_3d(
            title="منو يستفيد؟",
            value_text="لليوم التشكيلات",
            icon_name="building-fill",
            width=4.65,
            height=2.35,
            depth=0.32,
            accent=VIOLET,
            body_color=C.SURFACE_DEEP,
            title_size=46,
            value_size=44,
            tilt_deg=(8, 9),
        )
        frame_3d_safe(benefits)
        pair = rtl_row(pays, benefits, buff=0.55)
        fit(pair, HEADLINE_MAX_WIDTH)
        quiet = label_plate(
            secondary_lines(["وتصير أنت بس", "بتحقق الاختبارات"], TEAL, max_width=4.4),
            TEAL, pad_x=0.40, pad_y=0.18, fill=C.SHADOW, opacity=0.92,
            radius=0.16, stroke_width=2.5,
        )
        bottom = fit(
            VGroup(
                big("ثبتت تشكيلات ومناصب", size=50, color=GOLD),
                big("وما ثبتت معاملة بلا ورق", size=50, color=TEAL),
            ).arrange(DOWN, buff=0.22),
            7.6,
        )
        layout = Group(pair, quiet, bottom).arrange(DOWN, buff=0.32)
        layout.to_edge(DOWN, buff=0.62)
        clamp_safe(layout)
        cine(self, p, headline("الحسم", size=76),
             [(pays, "rise"), (benefits, "rise"),
              (quiet, "rise"), (bottom, "rise")])


class S122Verdict(Scene):
    """Verdict over a real gavel: three unmet conditions as 3D pillars."""
    def construct(self):
        p = CH11_PLATES.plate(
            "s122_final_verdict_no_law.jpg", darken=0.40, tint=0.50, blur=4,
            scrims=(("top", 0.96, 0.56), ("bottom", 0.92, 0.52)),
            z_index=-10,
        )
        items = []
        for name, color, text, sub in [
            ("file-earmark-x-fill", CORAL, "بلا قانون خاص", "بلا مسودة منشورة"),
            ("wallet-fill", GOLD, "كلفة غير معلنة", "بلا ميزانية واضحة"),
            ("diagram-3-fill", VIOLET, "صلاحيات مو محسومة", "تداخل بين الجهات"),
        ]:
            plq = institutional_plaque_3d(
                title=text,
                subtitle=sub,
                icon_name=name,
                width=3.25,
                height=2.45,
                depth=0.32,
                accent=color,
                body_color=C.SURFACE_DEEP,
                title_size=38,
                subtitle_size=30,
                tilt_deg=(9, -9),
            )
            frame_3d_safe(plq)
            items.append(plq)
        row = rtl_row(*items, buff=0.35)
        fit(row, HEADLINE_MAX_WIDTH)
        row.to_edge(DOWN, buff=0.62)
        clamp_safe(row)
        cine(self, p, headline("الحكم بالنتائج", size=72),
             [(i, "rise") for i in items])


class S123Year2015(Scene):
    """2015 precedent as three 3D stat pillars in RTL reading order."""
    def construct(self):
        p = CH11_PLATES.plate(
            "s123_year_2015_warning.jpg", darken=0.5, tint=0.4, focus=(0.5, 0.45),
            scrims=(("top", 0.9, 0.46), ("bottom", 0.92, 0.56)),
            z_index=-10,
        )
        blocks = []
        for val, color, title, sub, ic in [
            ("2015", CORAL, "وزارة العلوم دُمجت", "سابقة الدمج الإداري", "building-fill"),
            ("حوالي 11", GOLD, "ألف موظف تحوّلوا", "حسب منقول 2016", "people-fill"),
            ("نحو 9", CORAL, "سنين بلا تثبيت", "من دون قانون خاص", "clock-history"),
        ]:
            plq = institutional_plaque_3d(
                title=title,
                subtitle=sub,
                value_text=val,
                icon_name=ic,
                width=3.25,
                height=2.85,
                depth=0.32,
                accent=color,
                body_color=C.SURFACE_DEEP,
                title_size=36,
                subtitle_size=28,
                value_size=50,
                tilt_deg=(9, -9),
            )
            frame_3d_safe(plq)
            blocks.append(plq)
        row = rtl_row(*blocks, buff=0.35)
        fit(row, HEADLINE_MAX_WIDTH)
        row.to_edge(DOWN, buff=0.62)
        clamp_safe(row)
        cine(self, p, headline("سابقة خطرة", size=72),
             [(b, "pop") for b in blocks])


# Explicit reusable YouTube 16:9 End-Screen Overlay Safe Zones.
YOUTUBE_ENDSCREEN_SAFE_ZONES = {
    "left_video_card": {
        "scene": (-6.25, -1.85, -3.45, -0.95),
        "normalized": (0.0605, 0.6188, 0.3699, 0.9313),
        "kind": "video_card",
    },
    "right_video_card": {
        "scene": (1.85, 6.25, -3.45, -0.95),
        "normalized": (0.6301, 0.6188, 0.9395, 0.9313),
        "kind": "video_card",
    },
    "subscribe_element": {
        "scene": (-1.20, 1.20, -3.45, -1.05),
        "normalized": (0.4156, 0.6313, 0.5844, 0.9313),
        "kind": "subscribe_circle",
    },
}


def check_endscreen_safe_zones(mobjects, zones=None, margin=0.0):
    """Return a list of AABB collision dicts for any foreground mobject overlapping
    YouTube clickable end-screen overlay zones."""
    active_zones = YOUTUBE_ENDSCREEN_SAFE_ZONES if zones is None else zones
    collisions = []
    for mob in mobjects:
        if mob is None or getattr(mob, "lint_ignore", False):
            continue
        try:
            left = float(mob.get_left()[0])
            right = float(mob.get_right()[0])
            bottom = float(mob.get_bottom()[1])
            top = float(mob.get_top()[1])
        except Exception:
            continue
        if (right - left) <= 1e-6 or (top - bottom) <= 1e-6:
            continue
        label = getattr(mob, "source_text", None) or getattr(mob, "text", None) or type(mob).__name__
        for zone_name, spec in active_zones.items():
            zx0, zx1, zy0, zy1 = spec["scene"]
            ix = min(right, zx1 + margin) - max(left, zx0 - margin)
            iy = min(top, zy1 + margin) - max(bottom, zy0 - margin)
            if ix > 1e-3 and iy > 1e-3:
                collisions.append({
                    "zone": zone_name,
                    "label": str(label),
                    "mobject": type(mob).__name__,
                    "bbox": [round(left, 3), round(right, 3), round(bottom, 3), round(top, 3)],
                    "zone_bbox": [zx0, zx1, zy0, zy1],
                    "overlap_area": round(ix * iy, 4),
                })
    return collisions


class S124EndBridge(Scene):
    """Unbroken YouTube End-Screen Bridge (>= 6.0s active duration, 100% clear of
    YOUTUBE_ENDSCREEN_SAFE_ZONES and strictly inside SMPTE 80% X bounds)."""

    ENDSCREEN_ZONES = YOUTUBE_ENDSCREEN_SAFE_ZONES
    MIN_ACTIVE_DURATION = 6.0
    RETIRED_OVERLAY_PHOTO = "pexels_744461.jpg"

    def build(self):
        from pipeline.common import deep_icon

        p = CH11_PLATES.plate(
            "s124_end_bridge_science_story.jpg",
            darken=0.58,
            tint=0.34,
            scrims=(("top", 0.94, 0.48), ("bottom", 0.88, 0.46)),
            z_index=-10,
        )

        promise_main = fit(big("نختبر المعاملة من الموبايل، گدامكم", size=56, color=CREAM), 8.6)
        promise_sub_t = fit(big("اختبار عملي خطوة بخطوة على الواقع", size=44, color=C.TEAL_LIGHT), 7.8)
        promise_sub = label_plate(
            promise_sub_t, TEAL, pad_x=0.36, pad_y=0.16, fill=C.BG,
            opacity=0.94, radius=0.16, stroke_width=2.5,
        )
        promise_group = Group(promise_main, promise_sub).arrange(DOWN, buff=0.26)
        promise_group.to_edge(UP, buff=0.52)
        clamp_safe(promise_group)

        right_plaque = institutional_plaque_3d(
            title="اختبار المعاملة",
            subtitle="من الموبايل بلا ورق",
            icon_name="phone-fill",
            width=4.35,
            height=1.72,
            depth=0.28,
            accent=TEAL,
            body_color=C.SURFACE,
            title_size=42,
            subtitle_size=36,
            tilt_deg=(7, -8),
        )
        frame_3d_safe(right_plaque)

        left_plaque = institutional_plaque_3d(
            title="اشتركوا للمتابعة",
            subtitle="لا تفوّتوا الاختبار القادم",
            icon_name="bell-fill",
            width=4.35,
            height=1.72,
            depth=0.28,
            accent=GOLD,
            body_color=C.SURFACE,
            title_size=42,
            subtitle_size=36,
            tilt_deg=(7, 8),
        )
        frame_3d_safe(left_plaque)

        bridge_arrow = deep_icon("arrow-down", GOLD, height=0.68)
        plaques_row = rtl_row(right_plaque, bridge_arrow, left_plaque, buff=0.38)
        fit(plaques_row, HEADLINE_MAX_WIDTH)
        plaques_row.next_to(promise_group, DOWN, buff=0.22)
        clamp_safe(plaques_row)

        foreground = [promise_group, right_plaque, left_plaque, bridge_arrow]
        return p, foreground

    @staticmethod
    def play_closing_bridge_beat(scene, p, foreground):
        """Clean visual beat handler for the Chapter 14 closing bridge using
        word-aligned WriteRTL on the primary promise and flat 2D HUD locking."""
        from pipeline.arabic_text import pop_in, write_rtl

        promise_group, right_plaque, left_plaque, bridge_arrow = foreground
        promise_main, promise_sub = promise_group[0], promise_group[1]
        active_duration = 0.0

        word_ts = _bridge_word_timestamps(
            scene, getattr(promise_main, "source_text", "نختبر المعاملة من الموبايل، گدامكم"), 0.75
        )
        scene.play(
            write_rtl(promise_main, word_timestamps=word_ts, total_duration=0.75),
            pop_in(promise_sub, shift=UP * 0.24),
            p.animate.scale(1 / 1.03),
            run_time=0.75,
            rate_func=EASE.enter,
        )
        active_duration += 0.75

        scene.play(pop_in(right_plaque, shift=UP * 0.22), run_time=0.65, rate_func=EASE.enter)
        active_duration += 0.65

        scene.play(
            pop_in(left_plaque, shift=UP * 0.22),
            pop_in(bridge_arrow, shift=DOWN * 0.16),
            run_time=0.65,
            rate_func=EASE.enter,
        )
        active_duration += 0.65

        ambient_beats = (
            (1.20, lambda: scene.play(
                p.animate.scale(1.016),
                bridge_arrow.animate.shift(DOWN * 0.12),
                run_time=1.20,
                rate_func=EASE.standard,
            )),
            (1.20, lambda: scene.play(
                p.animate.shift(LEFT * 0.05),
                bridge_arrow.animate.shift(UP * 0.12),
                right_plaque.animate.scale(1.022),
                run_time=1.20,
                rate_func=EASE.standard,
            )),
            (1.20, lambda: scene.play(
                p.animate.scale(1.014),
                right_plaque.animate.scale(1 / 1.022),
                left_plaque.animate.scale(1.022),
                bridge_arrow.animate.shift(DOWN * 0.10),
                run_time=1.20,
                rate_func=EASE.standard,
            )),
            (1.20, lambda: scene.play(
                p.animate.shift(RIGHT * 0.05),
                left_plaque.animate.scale(1 / 1.022),
                bridge_arrow.animate.shift(UP * 0.10),
                run_time=1.20,
                rate_func=EASE.standard,
            )),
        )
        for beat_rt, beat_fn in ambient_beats:
            beat_fn()
            active_duration += beat_rt

        _lock_2d_hud(scene, p, promise_group)
        return active_duration

    def construct(self):
        from pipeline.common import ensure_logo, header, store_shot, transition_plate

        p, foreground = self.build()

        self.camera.background_color = C.BG
        logo = header()
        logo.set_z_index(1000)

        if not getattr(self, "animate_mode", False):
            for mob in foreground:
                mob.set_z_index(10)
            self.add(p, *foreground, logo)
            return

        ensure_logo(self)
        p.scale(1.05)

        active_duration = 0.0
        transition_plate(self, p, run_time=0.55)
        active_duration += 0.55

        if hasattr(self, "cue_sound"):
            self.cue_sound("hero_pop", label="S124EndBridge.promise")

        for mob in foreground:
            mob.set_z_index(10)

        active_duration += S124EndBridge.play_closing_bridge_beat(self, p, foreground)

        self._endbridge_active_duration = round(active_duration, 3)
        store_shot(self, Group(p, *foreground))
