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
    CAMERA_FOCUS_PUSHES = {
        "S21bDinarConversion": {"phi_deg": 18.0, "theta_deg": -12.0, "zoom": 1.07, "run_time": 0.65, "restore": True},
        "S28SalesNotProfit": {"phi_deg": 20.0, "theta_deg": 12.0, "zoom": 1.08, "run_time": 0.70, "restore": True},
        "S29bImpossible840": {"phi_deg": 22.0, "theta_deg": -14.0, "zoom": 1.09, "run_time": 0.70, "restore": True},
    }
    SHOTS = (
        s.S21TradeJump, s.S21bDinarConversion,
        s.S22OutsideTax, s.S24SocialAds,
        s.S28SalesNotProfit, s.S29TheMath,
        s.S29bImpossible840,
    )

    def cue_chapter_sfx(self):
        """Schedule Chapter 4 institutional SFX beats anchored to WORD_CUES."""
        self.cue_sound("counter_tick", label="ch04.s21_trade_jump", at=self.cue_times.get("S21:وستمية", 3.6))
        self.cue_sound("hero_pop", label="ch04.s21b_dinar_conversion", at=self.cue_times.get("S21b:يساوي", 10.4))
        self.cue_sound("alert", label="ch04.s22_outside_tax", at=self.cue_times.get("S22:التحصيل", 19.9))
        self.cue_sound("counter_tick", label="ch04.s29_tax_math", at=self.cue_times.get("S29:الناتج", 42.2))
        self.cue_sound("stinger", label="ch04.s29b_impossible_840", at=self.cue_times.get("S29b:المستحيل", 48.0))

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
            label="ch04.outro_focus",
        )


load_cue_times = Chapter04.load_cues
