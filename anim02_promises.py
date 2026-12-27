"""Chapter 2 animated — word-cue forced-alignment synchronisation.

Every element/motion is bound to a literal spoken word from
`video/script-round36.txt` (lines 7–11: Iraq Pass, Ur Portal, 1,048 services,
Zero Cash, Digital Dinar, 94% currency outside banks).
"""
from pathlib import Path

from components.sync import SyncedChapterScene
import shots02_promises as s

BUILD = Path(__file__).resolve().parent

# (cue_key matching shots02_promises.show_shot, literal spoken word in video/script-round36.txt, provisional s)
WORD_CUES = [
    ("S09:الاستعداد", "الاستعداد", 0.0),
    ("S09:لإطلاقه", "لإطلاقه", 1.4),
    ("S09:خدمات", "خدمات", 2.9),
    ("S10:وقبله", "وقبله", 5.2),
    ("S10:بوابة", "بوابة", 6.6),
    ("S12:نيسان", "بنيسان", 9.0),
    ("S12:ألف", "لألف", 10.4),
    ("S12:خدماتها", "خدماتها", 11.8),
    ("S12:اليوم", "اليوم", 13.2),
    ("S11:إلكترونية", "إلكترونية", 15.6),
    ("S11:ورقية", "ورقية", 17.2),
    ("S13:الاسم", "الاسم", 20.0),
    ("S13:نفسه", "نفسه", 21.3),
    ("S13:انستعمل", "انستعمل", 22.6),
    ("S13:كورونا", "كورونا", 24.0),
    ("S13:شهاداتها", "وشهاداتها", 25.4),
    ("S14:فالاختبار", "فالاختبار", 28.0),
    ("S14:عراق", "عراق", 29.2),
    ("S14:يوحّد", "يوحّد", 30.5),
    ("S14:لو", "لو", 31.8),
    ("S14:يكررها", "يكررها", 33.0),
    ("S15:الهدف", "الهدف", 35.8),
    ("S15:صفر", "صفر", 37.0),
    ("S15:نقد", "نقد", 38.2),
    ("S15:بالحرف", "بالحرف", 39.6),
    ("S15:تقليل", "تقليل", 41.0),
    ("S16:تقني", "تقني", 43.6),
    ("S16:الدينار", "الدينار", 45.0),
    ("S16:الإلكتروني", "الإلكتروني", 46.4),
    ("S16:البنك", "البنك", 47.8),
    ("S16:المركزي", "المركزي", 49.2),
    ("S17:أيلول", "أيلول", 52.0),
    ("S17:حوالي", "حوالي", 53.3),
    ("S17:أربعة", "أربعة", 54.6),
    ("S17:وتسعين", "وتسعين", 55.9),
    ("S17:العملة", "العملة", 57.2),
    ("S17:المصدرة", "المصدرة", 58.6),
    ("S17:التداول", "التداول", 60.0),
]


class Chapter02(SyncedChapterScene):
    animate_mode = True
    chapter_id = "ch02"
    asr_file = "cues-ch02_04-asr.json"
    word_cues = WORD_CUES
    build_dir = BUILD
    SHOTS = (
        s.S09IraqPass, s.S10UrExisting, s.S12Total1048, s.S11Counting,
        s.S13SameName, s.S14UnifyOrRepeat, s.S15ZeroCash, s.S16DigitalDinar,
        s.S17Cash94,
    )


load_cue_times = Chapter02.load_cues
