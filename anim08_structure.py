"""Chapter 8 animated — word-cue forced-alignment synchronisation & 3D focus push.

Every beat is bound to a literal spoken word from `video/script-round36.txt`
(lines 47–51: five transferred entities, seven work fields with
`orbital_network_3d`, General Company for Electronic Systems with
`building_tower_3d`, and disappearance of Science & Technology from the site).
"""
from pathlib import Path

from components.sync import SyncedChapterScene
import shots08_structure as s

BUILD = Path(__file__).resolve().parent

# (cue_key, literal spoken word in video/script-round36.txt, provisional s)
WORD_CUES = [
    ("s54.from_zero", "الصفر", 0.0),
    ("s54.five_entities", "خمس جهات", 1.8),
    ("s55.seven_fields", "سبع دوائر", 4.5),
    ("s55.work_fields", "مجالات عمل", 6.2),
    ("s55.three_groups", "ثلاث مجموعات", 8.0),
    ("s56.company", "الشركة العامة", 11.2),
    ("s56.industry", "للصناعة", 13.0),
    ("s57.staff", "ملاكاتها", 16.0),
    ("s57.assets", "وأصولها", 17.8),
    ("s59.pm_office", "مكتب رئيس الوزراء", 20.8),
    ("s59.nsa", "الأمن القومي", 22.8),
    ("s60.transferred", "نقل", 25.6),
    ("s61.one_roof", "بسقف واحد", 28.4),
    ("s62.disappeared", "واختفاء", 31.2),
    ("s62.science_tech", "العلوم والتكنولوجيا", 32.8),
    ("s65.not_cosmetic", "تفصيل شكلي", 35.8),
    ("s65.link", "يربطهم", 37.6),
]


class Chapter08(SyncedChapterScene):
    animate_mode = True
    chapter_id = "ch08"
    asr_file = "cues-ch08_10-asr.json"
    word_cues = WORD_CUES
    build_dir = BUILD
    CAMERA_FOCUS_PUSHES = {
        "S55SevenDirectorates": {"phi_deg": 24.0, "theta_deg": -15.0, "zoom": 1.08, "run_time": 0.70, "restore": True},
        "S56TheCompany": {"phi_deg": 20.0, "theta_deg": 14.0, "zoom": 1.07, "run_time": 0.65, "restore": True},
    }
    SHOTS = (
        s.S54NotFromZero, s.S55SevenDirectorates, s.S56TheCompany,
        s.S57StaffWithoutAssets, s.S59WhereFrom, s.S60BuiltOnTransferred,
        s.S61ToolsExisted, s.S62NameShrunk, s.S65NotCosmetic,
    )


load_cue_times = Chapter08.load_cues
