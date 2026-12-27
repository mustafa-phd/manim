"""Chapter 3 animated — word-cue forced-alignment synchronisation."""
from pipeline import ensure_episode_on_sys_path

ensure_episode_on_sys_path()
from chapters.anim_base import ChapterDriver, focus
from chapters import shots03_cloud as s

WORD_CUES = [
    ("S18:توطين", "توطين", 0.0),
    ("S18:البيانات", "البيانات", 1.2),
    ("S18:داخل", "داخل", 2.5),
    ("S18:البلد", "البلد", 3.8),
    ("S18:سحابة", "السحابة", 5.2),
    ("S18:حماية", "حماية", 6.4),
    ("S19:انفتح", "انفتح", 7.8),
    ("S19:وعشرين", "وعشرين", 9.2),
    ("S19:مذكرة", "مذكرة", 10.8),
    ("S19:وطنية", "وطنية", 12.2),
    ("S19b:اجتمع", "اجتمع", 15.0),
    ("S19b:كوكل", "كوكل", 16.4),
    ("S19b:كوميرس", "كوميرس", 17.8),
    ("S19b:مذكرة", "مذكرة", 19.2),
    ("S19b:وقّعت", "وقّعت", 20.6),
    ("S19b:استعداد", "استعدادها", 22.0),
    ("S19b:مشتغل", "مشتغل", 23.4),
    ("S19b:ملزماً", "ملزماً", 24.8),
    ("S20:تكملون", "تكملون", 27.6),
    ("S20:الموجود", "الموجود", 29.0),
    ("S20:خط ثاني بصفّه؟", "خط ثاني بصفّه؟", 30.6),
    ("S20:يملك", "يملك", 32.4),
]


class Chapter03(ChapterDriver):
    chapter_id = "ch03"
    asr_file = "cues-ch02_04-asr.json"
    word_cues = WORD_CUES
    CAMERA_FOCUS_PUSHES = {
        "S18CloudPromise": focus(18.0, -12.0, 1.07, 0.65),
        "S19bGoogleCommerce": focus(20.0, 12.0, 1.08, 0.70),
        "S20CloudQuestion": focus(16.0, -10.0, 1.07, 0.65),
    }
    SHOTS = (
        s.S18CloudPromise, s.S19CloudExists, s.S19bGoogleCommerce,
        s.S20CloudQuestion,
    )

    def cue_chapter_sfx(self):
        self.cue_sound("hero_pop", label="ch03.s18_data_localization", at=self.cue_at("S18:توطين", 0.0))
        self.cue_sound("transition", label="ch03.s19_national_cloud", at=self.cue_at("S19:مذكرة", 10.8))
        self.cue_sound("alert", label="ch03.s19b_nonbinding_mou", at=self.cue_at("S19b:ملزماً", 24.8))
        self.cue_sound("stinger", label="ch03.s20_ownership_question", at=self.cue_at("S20:يملك", 32.4))

    def construct(self):
        self.run_standard_chapter()
        self.camera_focus_push(**self.outro_focus_kwargs(theta_deg=8.0))


load_cue_times = Chapter03.load_cues
