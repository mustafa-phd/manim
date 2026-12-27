"""Chapter 1 animated — word-cue forced-alignment synchronisation."""
from pipeline import ensure_episode_on_sys_path

ensure_episode_on_sys_path()
from chapters.anim_base import ChapterDriver, focus
from chapters import shots01_opening as s

WORD_CUES = [
    ("s01.plate", "معاملتك", 0.0),
    ("s01.iraq_pass", "عراق باس", 0.6),
    ("s01.q", "الثانية", 1.2),
    ("s01.cloud", "الحوسبة السحابية", 1.9),
    ("s01.google_cloud", "كوكل كلاود", 2.4),
    ("s01.sub", "التطبيقات", 2.8),
    ("s01.loop", "منو يدفع", 4.0),
    ("s01.out", "تخلصك من الورق", 5.0),
    ("s02.plate", "الوزارة", 5.6),
    ("s02.doc", "قرار", 6.8),
    ("s02.hero", "خمسمية وتسعين", 8.4),
    ("s02.out", "بلا قانون", 10.4),
    ("s03.plate", "رسوم", 11.0),
    ("s03.q", "ترفع", 12.2),
    ("s03.lab", "التوصيل", 13.6),
    ("s03.out", "مناصب", 15.2),
    ("s04.plate", "فلوسك", 15.8),
    ("s04.hero", "فلوسك", 17.0),
    ("s04.unit", "المحك", 18.6),
    ("s04.out", "الوزارة", 20.0),
    ("s05.plate", "مقياس", 20.6),
    ("s05.iraq.name", "العراق", 21.8),
    ("s05.iraq.value", "أقل من النصف", 23.2),
    ("s05.out", "درجات من مية", 26.4),
    ("s06.plate", "انولدت", 27.0),
    ("s06.clay", "ألواح الطين", 28.2),
    ("s06.now", "الدولة الرقمية", 29.8),
    ("s06.tag", "بلا مصدر رسمي منشور", 30.8),
    ("s06.out", "الحكم", 31.8),
    ("s07.plate", "البرلمان", 32.4),
    ("s07.keep", "الاقتصاد الرقمي والحوكمة", 33.6),
    ("s07.drop1", "والعلوم", 35.4),
    ("s07.drop2", "والتكنولوجيا", 36.8),
    ("s07.q", "بلا", 38.4),
    ("s07.out", "الاسم", 40.0),
    ("s08.plate", "المواطن", 40.6),
    ("s08.citizen", "يفتر", 41.8),
    ("s08.path", "بين ورق ومراجعات", 43.2),
    ("s08.door", "تخلصك من الورق", 46.0),
    ("s08.out", "منو يدفع", 47.8),
]


class Chapter01(ChapterDriver):
    opening_mode = True
    chapter_id = "ch01"
    asr_file = "cues-ch01-asr.json"
    word_cues = WORD_CUES
    CAMERA_FOCUS_PUSHES = {
        "S02NoLaw": focus(16.0, -10.0, 1.07, 0.65),
        "S05Gtmi": focus(20.0, 12.0, 1.08, 0.70),
        "S08PaperMaze": focus(18.0, -12.0, 1.07, 0.65),
    }
    SHOTS = (
        s.S01Hook, s.S02NoLaw, s.S03Pocket, s.S04Dollar,
        s.S05Gtmi, s.S06Title, s.S07NameShrink, s.S08PaperMaze,
    )
    RETENTION_BEATS = (
        ("s01.loop", "ch01.rehook_opening_loop", "opening_hook"),
    )

    def cue_chapter_sfx(self):
        self.cue_sound("stinger", label="ch01.rehook_opening_loop", at=self.cue_at("s01.loop", 4.0))
        self.cue_sound("alert", label="ch01.s02_no_law_590", at=self.cue_at("s02.hero", 8.4))
        self.cue_sound("hero_pop", label="ch01.s04_money_at_stake", at=self.cue_at("s04.hero", 17.0))
        self.cue_sound("counter_tick", label="ch01.s05_gtmi_score", at=self.cue_at("s05.iraq.value", 23.2))
        self.cue_sound("stinger", label="ch01.s07_name_shrink", at=self.cue_at("s07.drop1", 35.4))
        self.cue_sound("transition", label="ch01.s08_paper_maze_exit", at=self.cue_at("s08.door", 46.0))

    def construct(self):
        self.run_standard_chapter()
        self.camera_focus_push(**self.outro_focus_kwargs(zoom=1.05, phi_deg=12.0, theta_deg=-8.0))


load_cue_times = Chapter01.load_cues
