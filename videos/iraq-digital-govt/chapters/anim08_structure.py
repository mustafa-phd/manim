"""Chapter 8 animated — word-cue forced-alignment synchronisation & 3D focus push."""
from pipeline import ensure_episode_on_sys_path

ensure_episode_on_sys_path()
from chapters.anim_base import ChapterDriver, focus
from chapters import shots08_structure as s

WORD_CUES = [
    ("s54.from_zero", "الصفر", 0.0),
    ("s54.five_entities", "خمس جهات", 1.8),
    ("s55.seven_fields", "سبع دوائر", 4.5),
    ("s55.work_fields", "مجالات عمل", 6.2),
    ("s55.three_groups", "ثلاث مجموعات", 8.0),
    ("rehook.ch08_turning_point", "وهنا نوصل لأكبر نقطة تحوّل بالقصة كلها", 9.6),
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


class Chapter08(ChapterDriver):
    chapter_id = "ch08"
    asr_file = "cues-ch08_10-asr.json"
    word_cues = WORD_CUES
    CAMERA_FOCUS_PUSHES = {
        "S54NotFromZero": focus(18.0, -10.0, 1.07, 0.65),
        "S55SevenDirectorates": focus(24.0, -15.0, 1.08, 0.70),
        "S56TheCompany": focus(20.0, 14.0, 1.07, 0.65),
        "S62NameShrunk": focus(18.0, -12.0, 1.07, 0.65),
    }
    SHOTS = (
        s.S54NotFromZero, s.S55SevenDirectorates, s.S56TheCompany,
        s.S57StaffWithoutAssets, s.S59WhereFrom, s.S60BuiltOnTransferred,
        s.S61ToolsExisted, s.S62NameShrunk, s.S65NotCosmetic,
    )
    RETENTION_BEATS = (
        ("rehook.ch08_turning_point", "ch08.rehook_turning_point", "trough_turn_3"),
    )

    def cue_chapter_sfx(self):
        self.cue_sound("hero_pop", label="ch08.s54_five_entities", at=self.cue_at("s54.five_entities", 1.8))
        self.cue_sound("counter_tick", label="ch08.s55_seven_fields", at=self.cue_at("s55.seven_fields", 4.5))
        self.cue_sound("stinger", label="ch08.rehook_turning_point", at=self.cue_at("rehook.ch08_turning_point", 9.6))
        self.cue_sound("transition", label="ch08.s56_general_company", at=self.cue_at("s56.company", 11.2))
        self.cue_sound("alert", label="ch08.s62_science_disappeared", at=self.cue_at("s62.disappeared", 31.2))
        self.cue_sound("stinger", label="ch08.s65_not_cosmetic", at=self.cue_at("s65.not_cosmetic", 35.8))

    def construct(self):
        self.run_standard_chapter()
        self.camera_focus_push(**self.outro_focus_kwargs())


load_cue_times = Chapter08.load_cues
