"""Chapter 4 animated — word-cue forced-alignment synchronisation.

Every element/motion is bound to a literal spoken word from
`video/script-round36.txt` (lines 15–19: e-commerce estimates $4B -> $5.5B ->
$5.6B, dinar unit conversion 5.6bn/1310 = $4.3M, outside tax collection,
social media ads, sales vs profit, $84M/$168M math, impossible $840M ceiling).
"""
from pathlib import Path

from components.sync import SyncedChapterScene
import shots04_money as s

BUILD = Path(__file__).resolve().parent

# (cue_key matching shots04_money.show_shot, literal spoken word in video/script-round36.txt, provisional s)
WORD_CUES = [
    ("S21:أربعة", "أربعة", 0.0),
    ("S21:خمسة", "خمسة", 1.8),
    ("S21:وستمية", "وستمية", 3.6),
    ("S21b:الأرجح", "الأرجح", 6.2),
    ("S21b:بالدينار", "بالدينار", 7.6),
    ("S21b:ألف", "ألف", 9.0),
    ("S21b:يساوي", "يساوي", 10.4),
    ("S21b:أربعة", "أربعة", 11.8),
    ("S22:عملياتها", "عملياتها", 14.5),
    ("S22:مراكز", "مراكز", 15.9),
    ("S22:خارج", "خارج", 17.2),
    ("S22:البلاد", "البلاد", 18.5),
    ("S22:التحصيل", "التحصيل", 19.9),
    ("S24:إعلانات", "إعلانات", 22.8),
    ("S24:ميديا", "ميديا", 24.1),
    ("S24:بلا", "بلا", 25.4),
    ("S24:مكاتب", "مكاتب", 26.8),
    ("S24:لبرّا", "لبرّا", 28.2),
    ("S28:خمسة", "خمسة", 31.0),
    ("S28:مو", "مو", 32.4),
    ("S28:أرباح", "أرباح", 33.8),
    ("S28:صافي", "صافي", 35.2),
    ("S29:خمسة", "خمسة", 38.0),
    ("S29:هامش", "هامش", 39.4),
    ("S29:ضريبة", "ضريبة", 40.8),
    ("S29:الناتج", "الناتج", 42.2),
    ("S29:مليون", "مليون", 43.6),
    ("S29:عشرين", "عشرين", 45.2),
    ("S29b:المستحيل", "المستحيل", 48.0),
    ("S29b:ثمانمية", "ثمانمية", 49.6),
    ("S29b:أقل", "أقل", 51.2),
]


class Chapter04(SyncedChapterScene):
    animate_mode = True
    chapter_id = "ch04"
    asr_file = "cues-ch02_04-asr.json"
    word_cues = WORD_CUES
    build_dir = BUILD
    SHOTS = (
        s.S21TradeJump, s.S21bDinarConversion,
        s.S22OutsideTax, s.S24SocialAds,
        s.S28SalesNotProfit, s.S29TheMath,
        s.S29bImpossible840,
    )


load_cue_times = Chapter04.load_cues
