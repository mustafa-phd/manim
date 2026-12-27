"""Chapter 12 animated — word-cue forced-alignment synchronisation."""
from pipeline import ensure_episode_on_sys_path

ensure_episode_on_sys_path()
from chapters.anim_base import ChapterDriver, focus
from chapters import shots12_supporters as s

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


class Chapter12(ChapterDriver):
    chapter_id = "ch12"
    asr_file = "cues-ch11_14-asr.json"
    word_cues = WORD_CUES
    CAMERA_FOCUS_PUSHES = {
        "S93bAhmedKazem": focus(18.0, -12.0, 1.07, 0.65),
        "S96DedicatedMinistry": focus(18.0, 10.0, 1.07, 0.65),
        "S97SignatureLaw2012": focus(20.0, 12.0, 1.08, 0.70),
        "S99MarketActivation": focus(18.0, -12.0, 1.07, 0.65),
        "S100CompetitorNotUnifier": focus(22.0, -14.0, 1.09, 0.70),
        "S101PowersUnsettled": focus(18.0, -10.0, 1.07, 0.65),
    }
    SHOTS = (
        s.S93ScatteredFields, s.S93bAhmedKazem, s.S94NoMinisterNoBudget,
        s.S95MinisterSolved, s.S96DedicatedMinistry, s.S97SignatureLaw2012,
        s.S98Instructions2025, s.S99MarketActivation,
        s.S100CompetitorNotUnifier, s.S101PowersUnsettled,
    )

    RETENTION_BEATS = (
        ("s93b.condition", "ch12.rehook_clear_powers", "condition_rehook_ch12"),
        ("s97.thirteen_years", "ch12.rehook_thirteen_years", "tension_rise_ch12"),
        ("s100.competitor", "ch12.rehook_competitor_risk", "sub_drop_ch12"),
    )

    def cue_chapter_sfx(self):
        self.cue_sound("hero_pop", label="ch12.s93_national_necessity", at=self.cue_at("s93.necessity", 0.0))
        self.cue_sound("tension_swell", gain_db=-21.0, label="ch12.rehook_clear_powers", at=self.cue_at("s93b.condition", 5.0))
        self.cue_sound("riser", gain_db=-21.5, label="ch12.rehook_thirteen_years", at=self.cue_at("s97.thirteen_years", 19.8))
        self.cue_sound("counter_tick", label="ch12.s97_thirteen_years", at=self.cue_at("s97.thirteen_years", 19.8))
        self.cue_sound("transition", label="ch12.s98_instructions_2025", at=self.cue_at("s98.instructions", 23.0))
        self.cue_sound("hero_pop", label="ch12.s99_market_activation", at=self.cue_at("s99.market", 26.2))
        self.cue_sound("sub_drop", gain_db=-20.5, label="ch12.rehook_competitor_risk", at=self.cue_at("s100.competitor", 29.4))
        self.cue_sound("alert", label="ch12.s100_competitor_risk", at=self.cue_at("s100.competitor", 29.4))
        self.cue_sound("stinger", label="ch12.s101_unsettled_draft", at=self.cue_at("s101.draft", 32.8))

    def construct(self):
        self.run_standard_chapter()
        self.camera_focus_push(**self.outro_focus_kwargs(theta_deg=8.0))


load_cue_times = Chapter12.load_cues
