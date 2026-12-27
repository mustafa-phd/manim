"""Chapter 12 animated — word-cue forced-alignment synchronisation.

Every beat is bound to a literal spoken word from `video/script-round36.txt`
(lines 73–75: supporters' strongest case, Ahmed Kazem's condition, no budget or
minister before transfer, dedicated ministry, 2012 E-Signature Law, 2025
instructions, market activation, competitor vs unifier, unsettled draft law).
"""
from pathlib import Path

from components.sync import SyncedChapterScene
import shots12_supporters as s

BUILD = Path(__file__).resolve().parent

# (cue_key, literal spoken word in video/script-round36.txt, provisional s)
WORD_CUES = [
    ("s93.necessity", "ضرورة وطنية", 0.0),
    ("s93b.ahmed_kazem", "وأحمد كاظم", 3.2),
    ("s93b.condition", "صلاحيات واضحة", 5.0),
    ("s94.no_budget", "ميزانية مستقلة", 8.2),
    ("s95.no_minister", "بلا وزير", 11.4),
    ("s96.dedicated", "وزارة مخصصة", 14.6),
    ("s97.sig_law", "قانون التوقيع الإلكتروني", 17.8),
    ("s97.thirteen_years", "تلطعش سنة", 19.8),
    ("s98.instructions", "تعليمات رقم واحد", 23.0),
    ("s99.market", "بالسوق", 26.2),
    ("s100.competitor", "نافس الوزير", 29.4),
    ("s101.draft", "مشروع قانون الاقتصاد الرقمي", 32.8),
]


class Chapter12(SyncedChapterScene):
    animate_mode = True
    chapter_id = "ch12"
    asr_file = "cues-ch11_14-asr.json"
    word_cues = WORD_CUES
    build_dir = BUILD
    CAMERA_FOCUS_PUSHES = {
        "S93bAhmedKazem": {"phi_deg": 18.0, "theta_deg": -12.0, "zoom": 1.07, "run_time": 0.65, "restore": True},
        "S96DedicatedMinistry": {"phi_deg": 18.0, "theta_deg": 10.0, "zoom": 1.07, "run_time": 0.65, "restore": True},
        "S97SignatureLaw2012": {"phi_deg": 20.0, "theta_deg": 12.0, "zoom": 1.08, "run_time": 0.70, "restore": True},
        "S99MarketActivation": {"phi_deg": 18.0, "theta_deg": -12.0, "zoom": 1.07, "run_time": 0.65, "restore": True},
        "S100CompetitorNotUnifier": {"phi_deg": 22.0, "theta_deg": -14.0, "zoom": 1.09, "run_time": 0.70, "restore": True},
        "S101PowersUnsettled": {"phi_deg": 18.0, "theta_deg": -10.0, "zoom": 1.07, "run_time": 0.65, "restore": True},
    }
    SHOTS = (
        s.S93ScatteredFields, s.S93bAhmedKazem, s.S94NoMinisterNoBudget,
        s.S95MinisterSolved, s.S96DedicatedMinistry, s.S97SignatureLaw2012,
        s.S98Instructions2025, s.S99MarketActivation,
        s.S100CompetitorNotUnifier, s.S101PowersUnsettled,
    )

    def cue_chapter_sfx(self):
        """Schedule Chapter 12 institutional SFX beats anchored to WORD_CUES."""
        self.cue_sound("hero_pop", label="ch12.s93_national_necessity", at=self.cue_times.get("s93.necessity", 0.0))
        self.cue_sound("counter_tick", label="ch12.s97_thirteen_years", at=self.cue_times.get("s97.thirteen_years", 19.8))
        self.cue_sound("transition", label="ch12.s98_instructions_2025", at=self.cue_times.get("s98.instructions", 23.0))
        self.cue_sound("hero_pop", label="ch12.s99_market_activation", at=self.cue_times.get("s99.market", 26.2))
        self.cue_sound("alert", label="ch12.s100_competitor_risk", at=self.cue_times.get("s100.competitor", 29.4))
        self.cue_sound("stinger", label="ch12.s101_unsettled_draft", at=self.cue_times.get("s101.draft", 32.8))

    def construct(self):
        self.init_cues(build_dir=self.build_dir, alignment_path=self.alignment_path)
        self.cue_chapter_sfx()
        self.run_chapter_shots(self.SHOTS)
        self.camera_focus_push(
            zoom=1.06,
            phi_deg=14.0,
            theta_deg=8.0,
            run_time=0.60,
            restore=True,
            label="ch12.outro_focus",
        )


load_cue_times = Chapter12.load_cues
