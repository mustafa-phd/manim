"""Chapter 13 animated — word-cue forced-alignment synchronisation & 3D focus push."""
from pipeline import ensure_episode_on_sys_path

ensure_episode_on_sys_path()
from chapters.anim_base import ChapterDriver, focus
from chapters import shots13_gtmi as s

WORD_CUES = [
    ("s102.gtmi", "نضج الحكومة الرقمية", 0.0),
    ("s102.score", "ستة وأربعين", 2.0),
    ("s102b.core", "بالأنظمة الأساسية", 5.2),
    ("s103.services", "وبتقديم الخدمات", 8.4),
    ("s105.engagement", "بمشاركة المواطنين", 11.8),
    ("s104.enablers", "وبالممكنات", 15.2),
    ("s107.gap", "الفجوة حوكمة", 18.6),
    ("s106.rounded", "أرقام المحاور مقرّبة", 22.0),
    ("s108.saudi", "السعودية", 25.4),
    ("s108.jordan", "والأردن", 27.2),
    ("s109.jordan_model", "وزارة اقتصاد رقمي وريادة", 30.6),
    ("s109.lesson", "جهة وحدة تقود", 33.0),
    ("s110.benchmark", "المعيار", 36.2),
]


class Chapter13(ChapterDriver):
    chapter_id = "ch13"
    asr_file = "cues-ch11_14-asr.json"
    word_cues = WORD_CUES
    CAMERA_FOCUS_PUSHES = {
        "S102GtmiRecall": focus(18.0, -12.0, 1.07, 0.65),
        "S106CoreAndTotal": focus(20.0, 12.0, 1.08, 0.70),
        "S108SaudiJordan": focus(22.0, -16.0, 1.09, 0.75),
        "S109JordanOneEntity": focus(18.0, -12.0, 1.07, 0.65),
        "S110Benchmark": focus(16.0, 10.0, 1.06, 0.65),
    }
    SHOTS = (
        s.S102GtmiRecall, s.S102bCore60, s.S103Services64, s.S105Engagement25,
        s.S104Enablers36, s.S107RealProblem, s.S106CoreAndTotal,
        s.S108SaudiJordan, s.S109JordanOneEntity, s.S110Benchmark,
    )

    RETENTION_BEATS = (
        ("s102.score", "ch13.rehook_gtmi_score", "benchmark_rehook_ch13"),
        ("s107.gap", "ch13.rehook_governance_gap", "sub_drop_ch13"),
        ("s109.lesson", "ch13.rehook_single_entity", "tension_rise_ch13"),
    )

    def cue_chapter_sfx(self):
        self.cue_sound("tension_swell", gain_db=-21.5, label="ch13.rehook_gtmi_score", at=self.cue_at("s102.score", 2.0))
        self.cue_sound("counter_tick", label="ch13.s102_gtmi_46_4", at=self.cue_at("s102.score", 2.0))
        self.cue_sound("sub_drop", gain_db=-20.5, label="ch13.rehook_governance_gap", at=self.cue_at("s107.gap", 18.6))
        self.cue_sound("alert", label="ch13.s107_governance_gap", at=self.cue_at("s107.gap", 18.6))
        self.cue_sound("counter_tick", label="ch13.s106_core_total_3d", at=self.cue_at("s106.rounded", 22.0))
        self.cue_sound("hero_pop", label="ch13.s108_saudi_jordan", at=self.cue_at("s108.saudi", 25.4))
        self.cue_sound("tension_riser", gain_db=-21.0, label="ch13.rehook_single_entity", at=self.cue_at("s109.lesson", 33.0))
        self.cue_sound("transition", label="ch13.s109_single_entity", at=self.cue_at("s109.lesson", 33.0))
        self.cue_sound("stinger", label="ch13.s110_benchmark", at=self.cue_at("s110.benchmark", 36.2))

    def construct(self):
        self.run_standard_chapter()
        self.camera_focus_push(**self.outro_focus_kwargs())


load_cue_times = Chapter13.load_cues
