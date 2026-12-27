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
    SHOTS = (
        s.S18CloudPromise, s.S19CloudExists, s.S19bGoogleCommerce,
        s.S20CloudQuestion,
    )


load_cue_times = Chapter03.load_cues
