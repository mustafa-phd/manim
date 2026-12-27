"""Chapter 13 animated — word-cue forced-alignment synchronisation & 3D focus push.

Every beat is bound to a literal spoken word from `video/script-round36.txt`
(lines 75–81: World Bank GTMI 2025 46.4/100 Group C, Core ~60, Services ~64,
Engagement ~25, Enablers ~36, Saudi >99.5 & Jordan >91 with `bar_chart_3d`,
Jordan single-entity model, and benchmark baseline with `institutional_plaque_3d`).
"""
from pathlib import Path

from components.sync import SyncedChapterScene
import shots13_gtmi as s

BUILD = Path(__file__).resolve().parent

# (cue_key, literal spoken word in video/script-round36.txt, provisional s)
WORD_CUES = [
    ("s102.gtmi", "نضج الحكومة الرقمية", 0.0),
    ("s102.score", "ستة وأربعين", 2.0),
    ("s102b.core", "بالأنظمة الأساسية", 5.2),
    ("s103.services", "وبتقديم الخدمات", 8.4),
    ("s105.engagement", "بمشاركة المواطنين", 11.8),
    ("s104.enablers", "وبالممكنات", 15.2),
    ("s107.gap", "الفجوة حوكمة", 18.6),
    ("s106.rounded", "أرقام المحاور مقرّبة", 22.0),
    ("s108.saudi", "السعودية", 25.4),
    ("s108.jordan", "والأردن", 27.2),
    ("s109.jordan_model", "وزارة اقتصاد رقمي وريادة", 30.6),
    ("s109.lesson", "جهة وحدة تقود", 33.0),
    ("s110.benchmark", "المعيار", 36.2),
]


class Chapter13(SyncedChapterScene):
    animate_mode = True
    chapter_id = "ch13"
    asr_file = "cues-ch11_14-asr.json"
    word_cues = WORD_CUES
    build_dir = BUILD
    CAMERA_FOCUS_PUSHES = {
        "S108SaudiJordan": {"phi_deg": 22.0, "theta_deg": -16.0, "zoom": 1.09, "run_time": 0.75, "restore": True},
        "S110Benchmark": {"phi_deg": 16.0, "theta_deg": 10.0, "zoom": 1.06, "run_time": 0.65, "restore": True},
    }
    SHOTS = (
        s.S102GtmiRecall, s.S102bCore60, s.S103Services64, s.S105Engagement25,
        s.S104Enablers36, s.S107RealProblem, s.S106CoreAndTotal,
        s.S108SaudiJordan, s.S109JordanOneEntity, s.S110Benchmark,
    )


load_cue_times = Chapter13.load_cues
