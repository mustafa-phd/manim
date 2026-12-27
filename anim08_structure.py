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
        "S54NotFromZero": {"phi_deg": 18.0, "theta_deg": -10.0, "zoom": 1.07, "run_time": 0.65, "restore": True},
        "S55SevenDirectorates": {"phi_deg": 24.0, "theta_deg": -15.0, "zoom": 1.08, "run_time": 0.70, "restore": True},
        "S56TheCompany": {"phi_deg": 20.0, "theta_deg": 14.0, "zoom": 1.07, "run_time": 0.65, "restore": True},
        "S62NameShrunk": {"phi_deg": 18.0, "theta_deg": -12.0, "zoom": 1.07, "run_time": 0.65, "restore": True},
    }
    SHOTS = (
        s.S54NotFromZero, s.S55SevenDirectorates, s.S56TheCompany,
        s.S57StaffWithoutAssets, s.S59WhereFrom, s.S60BuiltOnTransferred,
        s.S61ToolsExisted, s.S62NameShrunk, s.S65NotCosmetic,
    )

    def cue_chapter_sfx(self):
        """Schedule Chapter 8 institutional SFX beats anchored to WORD_CUES."""
        self.cue_sound("hero_pop", label="ch08.s54_five_entities", at=self.cue_times.get("s54.five_entities", 1.8))
        self.cue_sound("counter_tick", label="ch08.s55_seven_fields", at=self.cue_times.get("s55.seven_fields", 4.5))
        self.cue_sound("transition", label="ch08.s56_general_company", at=self.cue_times.get("s56.company", 11.2))
        self.cue_sound("alert", label="ch08.s62_science_disappeared", at=self.cue_times.get("s62.disappeared", 31.2))
        self.cue_sound("stinger", label="ch08.s65_not_cosmetic", at=self.cue_times.get("s65.not_cosmetic", 35.8))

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
            label="ch08.outro_focus",
        )


load_cue_times = Chapter08.load_cues
