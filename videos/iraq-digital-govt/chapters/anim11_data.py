"""Chapter 11 animated — word-cue forced-alignment synchronisation & 3D focus push."""
from pipeline import ensure_episode_on_sys_path

ensure_episode_on_sys_path()
from chapters.anim_base import ChapterDriver, focus
from chapters import shots11_data as s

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


class Chapter11(ChapterDriver):
    chapter_id = "ch11"
    asr_file = "cues-ch11_14-asr.json"
    word_cues = WORD_CUES
    CAMERA_FOCUS_PUSHES = {
        "S87SensitiveTransfer": focus(18.0, -10.0, 1.07, 0.65),
        "S90OneRoofOneApp": focus(20.0, -14.0, 1.08, 0.70),
        "S92bDataGovernance": focus(18.0, 10.0, 1.07, 0.65),
        "S91DraftOnly": focus(20.0, -12.0, 1.08, 0.70),
        "S89WhoSeesData": focus(20.0, 12.0, 1.08, 0.70),
    }
    SHOTS = (
        s.S87SensitiveTransfer, s.S90OneRoofOneApp, s.S88FearNotTransfer,
        s.S92bDataGovernance, s.S91DraftOnly, s.S92NoDate, s.S89WhoSeesData,
    )

    RETENTION_BEATS = (
        ("s90.unified_app", "ch11.rehook_unified_app", "tension_rise_ch11"),
        ("s91.no_law", "ch11.rehook_no_privacy_law", "sub_drop_ch11"),
        ("s89.who_sees", "ch11.rehook_who_sees_data", "accountability_rehook_ch11"),
    )

    def cue_chapter_sfx(self):
        self.cue_sound("hero_pop", label="ch11.s87_sensitive_data", at=self.cue_at("s87.sensitive", 0.0))
        self.cue_sound("tension_riser", gain_db=-21.0, label="ch11.rehook_unified_app", at=self.cue_at("s90.unified_app", 4.6))
        self.cue_sound("hero_pop", label="ch11.s90_unified_app", at=self.cue_at("s90.unified_app", 4.6))
        self.cue_sound("transition", label="ch11.s92b_data_governance", at=self.cue_at("s92b.framework", 13.0))
        self.cue_sound("sub_drop", gain_db=-20.5, label="ch11.rehook_no_privacy_law", at=self.cue_at("s91.no_law", 16.2))
        self.cue_sound("alert", label="ch11.s91_no_protection_law", at=self.cue_at("s91.no_law", 16.2))
        self.cue_sound("tension_swell", gain_db=-21.0, label="ch11.rehook_who_sees_data", at=self.cue_at("s89.who_sees", 24.4))
        self.cue_sound("stinger", label="ch11.s89_leak_accountability", at=self.cue_at("s89.leaked", 26.6))

    def construct(self):
        self.run_standard_chapter()
        self.camera_focus_push(**self.outro_focus_kwargs())


load_cue_times = Chapter11.load_cues
