"""Chapter 1 animated — word-cue forced-alignment synchronisation.

Every visual element/movement is bound to a literal spoken word/phrase from
`video/script-round36.txt`. `SyncedChapterScene` loads verified ASR timestamps
from `build/cues-ch01-asr.json` (or `MANIM_ALIGNMENT_JSON`) via the single
canonical `components.sync.load_cue_times()` and falls back to provisional
preview timings only until forced alignment is generated.
"""
from pathlib import Path

from components.sync import SyncedChapterScene
import shots01_opening as s

BUILD = Path(__file__).resolve().parent

# (cue_key, literal spoken word/phrase in video/script-round36.txt, provisional start s)
WORD_CUES = [
    ("s01.plate", "معاملتك", 0.0),
    ("s01.q", "الثانية", 1.2),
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


class Chapter01(SyncedChapterScene):
    animate_mode = True
    opening_mode = True
    chapter_id = "ch01"
    asr_file = "cues-ch01-asr.json"
    word_cues = WORD_CUES
    build_dir = BUILD
    SHOTS = (
        s.S01Hook, s.S02NoLaw, s.S03Pocket, s.S04Dollar,
        s.S05Gtmi, s.S06Title, s.S07NameShrink, s.S08PaperMaze,
    )


load_cue_times = Chapter01.load_cues
