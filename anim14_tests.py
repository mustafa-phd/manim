"""Chapter 14 animated — word-cue forced-alignment synchronisation & 3D focus push.

Every beat is bound to a literal spoken word from `video/script-round36.txt`
(lines 83–91: three practical tests with `institutional_plaque_3d`, mid-January
audit, 100-day plan, transparent accounting, feasibility study, draft law, data
& researcher protection, real mobile transaction, verdict, 2015 warning, 2027
budget postponement update, who pays/who benefits, and viewer comments CTA).
"""
from pathlib import Path

from components.sync import SyncedChapterScene
import shots14_tests as s

BUILD = Path(__file__).resolve().parent

# (cue_key, literal spoken word in video/script-round36.txt, provisional s)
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


class Chapter14(SyncedChapterScene):
    animate_mode = True
    chapter_id = "ch14"
    asr_file = "cues-ch11_14-asr.json"
    word_cues = WORD_CUES
    build_dir = BUILD
    CAMERA_FOCUS_PUSHES = {
        "S111ThreeTests": {"phi_deg": 18.0, "theta_deg": -12.0, "zoom": 1.07, "run_time": 0.65, "restore": True},
        "S114HundredDayPlan": {"phi_deg": 18.0, "theta_deg": -10.0, "zoom": 1.07, "run_time": 0.65, "restore": True},
        "S119RealTransaction": {"phi_deg": 20.0, "theta_deg": 12.0, "zoom": 1.08, "run_time": 0.70, "restore": True},
        "S122Verdict": {"phi_deg": 20.0, "theta_deg": -12.0, "zoom": 1.08, "run_time": 0.70, "restore": True},
        "S123Year2015": {"phi_deg": 18.0, "theta_deg": 10.0, "zoom": 1.07, "run_time": 0.65, "restore": True},
        "S121bWhoPaysWhoBenefits": {"phi_deg": 16.0, "theta_deg": -10.0, "zoom": 1.07, "run_time": 0.65, "restore": True},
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

    def cue_chapter_sfx(self):
        """Schedule Chapter 14 institutional SFX beats anchored to WORD_CUES
        (preserves S124EndBridge safe-zone end-screen SFX & ambient bridge untouched)."""
        self.cue_sound("hero_pop", label="ch14.s111_three_tests", at=self.cue_times.get("s111.three_tests", 0.0))
        self.cue_sound("counter_tick", label="ch14.s114_hundred_days", at=self.cue_times.get("s114.hundred_days", 6.2))
        self.cue_sound("alert", label="ch14.s117_transparency_gap", at=self.cue_times.get("s117.transparency", 22.2))
        self.cue_sound("stinger", label="ch14.s122_results_verdict", at=self.cue_times.get("s122.verdict", 31.8))
        self.cue_sound("counter_tick", label="ch14.s123_year_2015_warning", at=self.cue_times.get("s123.year_2015", 35.0))
        self.cue_sound("hero_pop", label="ch14.s121b_who_pays_payoff", at=self.cue_times.get("s121b.who_pays", 44.6))

    def construct(self):
        self.init_cues(build_dir=self.build_dir, alignment_path=self.alignment_path)
        self.cue_chapter_sfx()
        self.run_chapter_shots(self.SHOTS)
        self.camera_focus_push(
            zoom=1.04,
            phi_deg=8.0,
            theta_deg=0.0,
            run_time=0.55,
            restore=True,
            label="ch14.closing_settle",
        )


load_cue_times = Chapter14.load_cues
