"""Chapter 6 animated — word-cue forced-alignment synchronisation."""
from pipeline import ensure_episode_on_sys_path

ensure_episode_on_sys_path()
from chapters.anim_base import ChapterDriver, focus
from chapters import shots06_origin as s

WORD_CUES = [
    ("s37.road", "أول", 0.70),
    ("s37.apr", "سنة", 1.85),
    ("s37.sep", "لأيلول", 3.00),
    ("s37.jun", "بحزيران", 4.15),
    ("s37.oct", "بيوم", 5.30),
    ("s38.adviser", "كمستشار", 8.85),
    ("s38.idea", "بدايتها", 10.00),
    ("s38.overlap", "تداخلت", 11.15),
    ("s38.badge", "أربعة", 12.30),
    ("s39.feasibility", "بحزيران", 15.85),
    ("s39.hero", "مية", 17.00),
    ("s39.reported", "بلا", 18.15),
    ("s39.two", "وثيقتين", 19.30),
    ("s40.darraji", "الدراجي", 25.15),
    ("s40.right_words", "يگول", 26.30),
    ("s40.left_words", "الحقيبة", 28.60),
    ("s40.vs", "الولادة", 29.75),
    ("s41.thread_r", "والروايتان", 33.30),
    ("s41.right", "أحد", 34.45),
    ("s41.thread_l", "الثانية", 35.60),
    ("s41.left", "الحقيبة", 36.75),
    ("s41.knot", "مشروع", 37.90),
    ("s41.verdict", "مشروع", 39.05),
    ("rehook.ch06_budget_stakes", "بس قبل لا نحكم على ولادة الوزارة", 40.80),
    ("s42.rows", "بيوم", 42.60),
    ("s42.hands", "التصويت", 43.75),
    ("s42.box", "البرلمان", 44.90),
    ("s42.ballot", "التصويت", 46.05),
    ("s42.check", "نالوا", 47.20),
    ("s42.vote", "بيوم", 48.35),
    ("s42.minister", "محمد", 49.50),
    ("s43.crane", "ومنو", 53.05),
    ("s43.masters", "ماجستير", 54.20),
    ("s43.reconstruction", "للإعمار", 55.35),
    ("s43.industry", "للصناعة", 56.50),
    ("s43.name", "يقودها", 57.65),
    ("s44.belt", "ورأس", 61.20),
    ("s44.military", "التصنيع", 62.35),
    ("s44.adviser", "مستشار", 63.50),
    ("s44.digital", "تكفي", 64.65),
]


class Chapter06(ChapterDriver):
    chapter_id = "ch06"
    asr_file = "cues-ch05_07-asr.json"
    word_cues = WORD_CUES
    CAMERA_FOCUS_PUSHES = {
        "S37Timeline": focus(16.0, -10.0, 1.06, 0.65),
        "S39Study133": focus(18.0, -12.0, 1.07, 0.65),
        "S42VoteFirstMinister": focus(20.0, 14.0, 1.08, 0.70),
        "S44CvVerdict": focus(16.0, -10.0, 1.07, 0.65),
    }
    SHOTS = (
        s.S37Timeline, s.S38Overlap, s.S39Study133, s.S40TwoStories,
        s.S41BothExplain, s.S42VoteFirstMinister, s.S43CvMinistries,
        s.S44CvVerdict,
    )
    RETENTION_BEATS = (
        ("rehook.ch06_budget_stakes", "ch06.rehook_budget_stakes", "trough_turn_1"),
    )

    def cue_chapter_sfx(self):
        self.cue_sound("transition", label="ch06.s37_origin_timeline", at=self.cue_at("s37.road", 0.70))
        self.cue_sound("counter_tick", label="ch06.s39_study_133_pages", at=self.cue_at("s39.hero", 17.00))
        self.cue_sound("alert", label="ch06.s40_two_stories", at=self.cue_at("s40.vs", 29.75))
        self.cue_sound("stinger", label="ch06.rehook_budget_stakes", at=self.cue_at("rehook.ch06_budget_stakes", 40.80))
        self.cue_sound("hero_pop", label="ch06.s42_parliament_vote", at=self.cue_at("s42.check", 47.20))
        self.cue_sound("stinger", label="ch06.s44_cv_verdict", at=self.cue_at("s44.digital", 64.65))

    def construct(self):
        self.run_standard_chapter()
        self.camera_focus_push(**self.outro_focus_kwargs(theta_deg=8.0))


load_cue_times = Chapter06.load_cues
