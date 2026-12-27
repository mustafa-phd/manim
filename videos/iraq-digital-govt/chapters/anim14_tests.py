"""Chapter 14 animated — word-cue forced-alignment synchronisation & 3D focus push."""
from pipeline import ensure_episode_on_sys_path

ensure_episode_on_sys_path()
from chapters.anim_base import ChapterDriver, focus
from chapters import shots14_tests as s

WORD_CUES = [
    ("s111.three_tests", "بالاختبارات الثلاثة", 0.0),
    ("s113.mid_jan", "نص كانون الثاني", 3.0),
    ("s114.hundred_days", "بخطة المية يوم", 6.2),
    ("s118.account", "أولاً، الحساب", 9.4),
    ("s112.feasibility", "ودراسة الجدوى", 12.6),
    ("s115.draft_law", "ثانياً، القانون", 15.8),
    ("s116.protect", "ويحمي البيانات والباحثين", 19.0),
    ("s117.transparency", "الشفافية ما تحققت", 22.2),
    ("s117b.start_end", "بدايتها ونهايتها", 25.4),
    ("s119.transaction", "وثالثاً، المعاملة", 28.6),
    ("s122.verdict", "الحكم بالنتائج", 31.8),
    ("s123.year_2015", "بدمج ألفين وخمسطعش", 35.0),
    ("s121a.postponed", "تصويت موازنة", 38.2),
    ("s121.return", "وبالمتابعة", 41.4),
    ("s121b.who_pays", "منو يدفع", 44.6),
    ("s121b.who_benefits", "منو يستفيد", 46.6),
    ("s120.comments", "بالتعليقات", 49.8),
    ("s124.end_bridge", "من الموبايل", 53.0),
    ("s124.followup", "گدامكم", 55.6),
    ("s124.ambient", "نص كانون الثاني", 58.2),
    ("s124.out", "الاختبارات", 60.6),
]


class Chapter14(ChapterDriver):
    chapter_id = "ch14"
    asr_file = "cues-ch11_14-asr.json"
    word_cues = WORD_CUES
    CAMERA_FOCUS_PUSHES = {
        "S111ThreeTests": focus(18.0, -12.0, 1.07, 0.65),
        "S114HundredDayPlan": focus(18.0, -10.0, 1.07, 0.65),
        "S119RealTransaction": focus(20.0, 12.0, 1.08, 0.70),
        "S122Verdict": focus(20.0, -12.0, 1.08, 0.70),
        "S123Year2015": focus(18.0, 10.0, 1.07, 0.65),
        "S121bWhoPaysWhoBenefits": focus(16.0, -10.0, 1.07, 0.65),
    }
    SHOTS = (
        s.S111ThreeTests, s.S113DraftDeadline, s.S114HundredDayPlan,
        s.S118TransparentAccount, s.S112FeasibilityStudy,
        s.S115DraftMustSettle, s.S116DataAndResearchers,
        s.S117PrepareNotPublish, s.S117bHundredDayRequirements,
        s.S119RealTransaction, s.S122Verdict, s.S123Year2015,
        s.S121aBudgetVotePostponed, s.S121SubscribeReturn,
        s.S121bWhoPaysWhoBenefits, s.S120CommentsQuestion, s.S124EndBridge,
    )

    RETENTION_BEATS = (
        ("s111.three_tests", "ch14.rehook_three_tests", "climax_rehook_ch14"),
        ("s117.transparency", "ch14.rehook_transparency_gap", "tension_rise_ch14"),
        ("s122.verdict", "ch14.rehook_results_verdict", "sub_drop_ch14"),
        ("s121b.who_pays", "ch14.rehook_who_pays_payoff", "closing_payoff_ch14"),
    )

    def cue_chapter_sfx(self):
        self.cue_sound("riser", gain_db=-21.5, label="ch14.rehook_three_tests", at=self.cue_at("s111.three_tests", 0.0))
        self.cue_sound("hero_pop", label="ch14.s111_three_tests", at=self.cue_at("s111.three_tests", 0.0))
        self.cue_sound("counter_tick", label="ch14.s114_hundred_days", at=self.cue_at("s114.hundred_days", 6.2))
        self.cue_sound("tension_riser", gain_db=-21.0, label="ch14.rehook_transparency_gap", at=self.cue_at("s117.transparency", 22.2))
        self.cue_sound("alert", label="ch14.s117_transparency_gap", at=self.cue_at("s117.transparency", 22.2))
        self.cue_sound("sub_drop", gain_db=-20.5, label="ch14.rehook_results_verdict", at=self.cue_at("s122.verdict", 31.8))
        self.cue_sound("stinger", label="ch14.s122_results_verdict", at=self.cue_at("s122.verdict", 31.8))
        self.cue_sound("counter_tick", label="ch14.s123_year_2015_warning", at=self.cue_at("s123.year_2015", 35.0))
        self.cue_sound("tension_swell", gain_db=-21.0, label="ch14.rehook_who_pays_payoff", at=self.cue_at("s121b.who_pays", 44.6))
        self.cue_sound("hero_pop", label="ch14.s121b_who_pays_payoff", at=self.cue_at("s121b.who_pays", 44.6))

    def construct(self):
        self.run_standard_chapter()
        self.camera_focus_push(
            **self.outro_focus_kwargs(
                zoom=1.04,
                phi_deg=8.0,
                theta_deg=0.0,
                run_time=0.55,
                label="ch14.closing_settle",
            )
        )


load_cue_times = Chapter14.load_cues
