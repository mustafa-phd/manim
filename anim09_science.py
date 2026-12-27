"""Chapter 9 animated — word-cue forced-alignment synchronisation.

Every beat is bound to a literal spoken word from `video/script-round36.txt`
(lines 53–57: Science & Technology ministry 2003, 2015 merger into Higher
Education, 9 years without law, Law 17 of 2024, 4,000 staff, Jadriya protests,
PM guarantee directive, legal challenge, and research future).
"""
from pathlib import Path

from components.sync import SyncedChapterScene
import shots09_science as s

BUILD = Path(__file__).resolve().parent

# (cue_key, literal spoken word in video/script-round36.txt, provisional s)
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
]


class Chapter09(SyncedChapterScene):
    animate_mode = True
    chapter_id = "ch09"
    asr_file = "cues-ch08_10-asr.json"
    word_cues = WORD_CUES
    build_dir = BUILD
    SHOTS = (
        s.S66NoExplanation, s.S67Founded2003, s.S68Merged2015, s.S69NineYears,
        s.S70Law17, s.S71FourThousand, s.S72Protests, s.S73PmGuarantee,
        s.S74CourtCase, s.S76ResearchFuture,
    )


load_cue_times = Chapter09.load_cues
