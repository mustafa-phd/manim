"""Chapter 11 animated — word-cue forced-alignment synchronisation & 3D focus push.

Every beat is bound to a literal spoken word from `video/script-round36.txt`
(line 71: sensitive citizen/cyber/geo data with `institutional_plaque_3d`,
unified app, sectoral controls, 17 Dec data governance framework, absence of
personal data protection law/regulator/date, and accountability question).
"""
from pathlib import Path

from components.sync import SyncedChapterScene
import shots11_data as s

BUILD = Path(__file__).resolve().parent

# (cue_key, literal spoken word in video/script-round36.txt, provisional s)
WORD_CUES = [
    ("s87.sensitive", "بيانات حساسة", 0.0),
    ("s87.streams", "جغرافية", 1.8),
    ("s90.unified_app", "بتطبيق موحد", 4.6),
    ("s88.sectoral", "ضوابط قطاعية", 7.8),
    ("s92b.committee", "اللجنة العليا", 11.0),
    ("s92b.framework", "لحوكمة البيانات", 13.0),
    ("s91.no_law", "لحماية البيانات الشخصية", 16.2),
    ("s92.no_regulator", "جهة رقابة مختصة", 19.4),
    ("s92.no_date", "ولا تاريخ", 21.2),
    ("s89.who_sees", "فمنو يطلع على البيانات", 24.4),
    ("s89.leaked", "إذا تسربت", 26.6),
]


class Chapter11(SyncedChapterScene):
    animate_mode = True
    chapter_id = "ch11"
    asr_file = "cues-ch11_14-asr.json"
    word_cues = WORD_CUES
    build_dir = BUILD
    CAMERA_FOCUS_PUSHES = {
        "S87SensitiveTransfer": {"phi_deg": 18.0, "theta_deg": -10.0, "zoom": 1.07, "run_time": 0.65, "restore": True},
        "S90OneRoofOneApp": {"phi_deg": 20.0, "theta_deg": -14.0, "zoom": 1.08, "run_time": 0.70, "restore": True},
        "S92bDataGovernance": {"phi_deg": 18.0, "theta_deg": 10.0, "zoom": 1.07, "run_time": 0.65, "restore": True},
        "S91DraftOnly": {"phi_deg": 20.0, "theta_deg": -12.0, "zoom": 1.08, "run_time": 0.70, "restore": True},
        "S89WhoSeesData": {"phi_deg": 20.0, "theta_deg": 12.0, "zoom": 1.08, "run_time": 0.70, "restore": True},
    }
    SHOTS = (
        s.S87SensitiveTransfer, s.S90OneRoofOneApp, s.S88FearNotTransfer,
        s.S92bDataGovernance, s.S91DraftOnly, s.S92NoDate, s.S89WhoSeesData,
    )

    def cue_chapter_sfx(self):
        """Schedule Chapter 11 institutional SFX beats anchored to WORD_CUES."""
        self.cue_sound("hero_pop", label="ch11.s87_sensitive_data", at=self.cue_times.get("s87.sensitive", 0.0))
        self.cue_sound("hero_pop", label="ch11.s90_unified_app", at=self.cue_times.get("s90.unified_app", 4.6))
        self.cue_sound("transition", label="ch11.s92b_data_governance", at=self.cue_times.get("s92b.framework", 13.0))
        self.cue_sound("alert", label="ch11.s91_no_protection_law", at=self.cue_times.get("s91.no_law", 16.2))
        self.cue_sound("stinger", label="ch11.s89_leak_accountability", at=self.cue_times.get("s89.leaked", 26.6))

    def construct(self):
        self.init_cues(build_dir=self.build_dir, alignment_path=self.alignment_path)
        self.cue_chapter_sfx()
        self.run_chapter_shots(self.SHOTS)
        self.camera_focus_push(
            zoom=1.06,
            phi_deg=14.0,
            theta_deg=-10.0,
            run_time=0.60,
            restore=True,
            label="ch11.outro_focus",
        )


load_cue_times = Chapter11.load_cues
