"""Chapter 12 animated — word-cue forced-alignment synchronisation.

Every beat is bound to a literal spoken word from `video/script-round36.txt`
(lines 73–75: supporters' strongest case, Ahmed Kazem's condition, no budget or
minister before transfer, dedicated ministry, 2012 E-Signature Law, 2025
instructions, market activation, competitor vs unifier, unsettled draft law).
"""
from pathlib import Path

from components.sync import SyncedChapterScene
import shots12_supporters as s

BUILD = Path(__file__).resolve().parent

# (cue_key, literal spoken word in video/script-round36.txt, provisional s)
WORD_CUES = [
    ("s93.necessity", "ضرورة وطنية", 0.0),
    ("s93b.ahmed_kazem", "وأحمد كاظم", 3.2),
    ("s93b.condition", "صلاحيات واضحة", 5.0),
    ("s94.no_budget", "ميزانية مستقلة", 8.2),
    ("s95.no_minister", "بلا وزير", 11.4),
    ("s96.dedicated", "وزارة مخصصة", 14.6),
    ("s97.sig_law", "قانون التوقيع الإلكتروني", 17.8),
    ("s97.thirteen_years", "تلطعش سنة", 19.8),
    ("s98.instructions", "تعليمات رقم واحد", 23.0),
    ("s99.market", "بالسوق", 26.2),
    ("s100.competitor", "نافس الوزير", 29.4),
    ("s101.draft", "مشروع قانون الاقتصاد الرقمي", 32.8),
]


class Chapter12(SyncedChapterScene):
    animate_mode = True
    chapter_id = "ch12"
    asr_file = "cues-ch11_14-asr.json"
    word_cues = WORD_CUES
    build_dir = BUILD
    SHOTS = (
        s.S93ScatteredFields, s.S93bAhmedKazem, s.S94NoMinisterNoBudget,
        s.S95MinisterSolved, s.S96DedicatedMinistry, s.S97SignatureLaw2012,
        s.S98Instructions2025, s.S99MarketActivation,
        s.S100CompetitorNotUnifier, s.S101PowersUnsettled,
    )


load_cue_times = Chapter12.load_cues
