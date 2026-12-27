"""Chapter 9 animated — word-cue forced-alignment synchronisation."""
from pipeline import ensure_episode_on_sys_path

ensure_episode_on_sys_path()
from chapters.anim_base import ChapterDriver, focus
from chapters import shots09_science as s

WORD_CUES = [
    ("s66.no_explanation", "بلا تفسير رسمي", 0.0),
    ("s67.founded_2003", "ألفين وتلاثة", 3.2),
    ("s68.merged_2015", "اندمجت", 6.5),
    ("s68.higher_ed", "التعليم العالي", 8.2),
    ("s69.nine_years", "تسع سنين", 11.4),
    ("s70.law17", "قانون سبعطعش", 14.6),
    ("s70.authority", "هيئة البحث العلمي", 16.4),
    ("s71.four_thousand", "أربعة آلاف", 19.6),
    ("s72.protests", "بمظاهرات", 22.8),
    ("s72.jadriya", "بالجادرية", 24.4),
    ("s73.pm_guarantee", "توجيه", 27.6),
    ("s73.not_law", "مو قانون", 29.4),
    ("s74.court_case", "طعن قضائي", 32.6),
    ("s74.how_transfer", "شلون تنقل", 34.4),
    ("s76.research_future", "البحث العلمي", 37.6),
    ("s76.long_term", "طويل الأمد", 39.8),
    ("rehook.ch09_practical_wall", "أكو مفاجأة أكبر تنتظركم بالتطبيق العملي", 41.6),
]


class Chapter09(ChapterDriver):
    chapter_id = "ch09"
    asr_file = "cues-ch08_10-asr.json"
    word_cues = WORD_CUES
    CAMERA_FOCUS_PUSHES = {
        "S67Founded2003": focus(18.0, -10.0, 1.07, 0.65),
        "S69NineYears": focus(18.0, -12.0, 1.07, 0.65),
        "S71FourThousand": focus(20.0, 12.0, 1.08, 0.70),
        "S74CourtCase": focus(22.0, -14.0, 1.08, 0.70),
    }
    SHOTS = (
        s.S66NoExplanation, s.S67Founded2003, s.S68Merged2015, s.S69NineYears,
        s.S70Law17, s.S71FourThousand, s.S72Protests, s.S73PmGuarantee,
        s.S74CourtCase, s.S76ResearchFuture,
    )
    RETENTION_BEATS = (
        ("rehook.ch09_practical_wall", "ch09.rehook_practical_wall", "rehook_60_70"),
    )

    def cue_chapter_sfx(self):
        self.cue_sound("alert", label="ch09.s66_no_explanation", at=self.cue_at("s66.no_explanation", 0.0))
        self.cue_sound("transition", label="ch09.s67_founded_2003", at=self.cue_at("s67.founded_2003", 3.2))
        self.cue_sound("counter_tick", label="ch09.s69_nine_years", at=self.cue_at("s69.nine_years", 11.4))
        self.cue_sound("counter_tick", label="ch09.s71_four_thousand", at=self.cue_at("s71.four_thousand", 19.6))
        self.cue_sound("hero_pop", label="ch09.s72_jadriya_protests", at=self.cue_at("s72.protests", 22.8))
        self.cue_sound("stinger", label="ch09.s74_court_challenge", at=self.cue_at("s74.court_case", 32.6))
        self.cue_sound("stinger", label="ch09.rehook_practical_wall", at=self.cue_at("rehook.ch09_practical_wall", 41.6))

    def construct(self):
        self.run_standard_chapter()
        self.camera_focus_push(**self.outro_focus_kwargs(theta_deg=8.0))


load_cue_times = Chapter09.load_cues
