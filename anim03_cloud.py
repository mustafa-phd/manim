"""Chapter 3 animated — word-cue forced-alignment synchronisation.

Every element/motion is bound to a literal spoken word from
`video/script-round36.txt` (line 13: data localization, National Data Center
cloud, Google & Commerce MoU, ownership question).
"""
from pathlib import Path

from components.sync import SyncedChapterScene
import shots03_cloud as s

BUILD = Path(__file__).resolve().parent

# (cue_key matching shots03_cloud.show_shot, literal spoken word in video/script-round36.txt, provisional s)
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
    ("S19b:غوغل", "غوغل", 16.4),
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


class Chapter03(SyncedChapterScene):
    animate_mode = True
    chapter_id = "ch03"
    asr_file = "cues-ch02_04-asr.json"
    word_cues = WORD_CUES
    build_dir = BUILD
    CAMERA_FOCUS_PUSHES = {
        "S18CloudPromise": {"phi_deg": 18.0, "theta_deg": -12.0, "zoom": 1.07, "run_time": 0.65, "restore": True},
        "S19bGoogleCommerce": {"phi_deg": 20.0, "theta_deg": 12.0, "zoom": 1.08, "run_time": 0.70, "restore": True},
        "S20CloudQuestion": {"phi_deg": 16.0, "theta_deg": -10.0, "zoom": 1.07, "run_time": 0.65, "restore": True},
    }
    SHOTS = (
        s.S18CloudPromise, s.S19CloudExists, s.S19bGoogleCommerce,
        s.S20CloudQuestion,
    )

    def cue_chapter_sfx(self):
        """Schedule Chapter 3 institutional SFX beats anchored to WORD_CUES."""
        self.cue_sound("hero_pop", label="ch03.s18_data_localization", at=self.cue_times.get("S18:توطين", 0.0))
        self.cue_sound("transition", label="ch03.s19_national_cloud", at=self.cue_times.get("S19:مذكرة", 10.8))
        self.cue_sound("alert", label="ch03.s19b_nonbinding_mou", at=self.cue_times.get("S19b:ملزماً", 24.8))
        self.cue_sound("stinger", label="ch03.s20_ownership_question", at=self.cue_times.get("S20:يملك", 32.4))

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
            label="ch03.outro_focus",
        )


load_cue_times = Chapter03.load_cues
