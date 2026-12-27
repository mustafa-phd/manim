"""Chapter 6 animated — word-cue forced-alignment synchronisation.

Every element/movement is bound to a literal spoken word from
`video/script-round36.txt` (lines 29–33: study timeline, 4–5 month advisership
overlap, June feasibility vs 133-page study, two origin narratives, minister CV).
"""
from pathlib import Path

from components.sync import SyncedChapterScene
import shots06_origin as s

BUILD = Path(__file__).resolve().parent

# (cue_key, literal spoken word in video/script-round36.txt, provisional s)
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


class Chapter06(SyncedChapterScene):
    animate_mode = True
    chapter_id = "ch06"
    asr_file = "cues-ch05_07-asr.json"
    word_cues = WORD_CUES
    build_dir = BUILD
    SHOTS = (
        s.S37Timeline, s.S38Overlap, s.S39Study133, s.S40TwoStories,
        s.S41BothExplain, s.S42VoteFirstMinister, s.S43CvMinistries,
        s.S44CvVerdict,
    )


load_cue_times = Chapter06.load_cues
