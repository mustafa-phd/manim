"""Chapter 4 animated — word-cue forced-alignment synchronisation."""
from pipeline import ensure_episode_on_sys_path

ensure_episode_on_sys_path()
from chapters.anim_base import ChapterDriver, focus
from chapters import shots04_money as s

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
    ("rehook.ch04_math_twist", "وهنا تنفتح المفاجأة اللي تغيّر كل الحساب", 29.6),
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


class Chapter04(ChapterDriver):
    chapter_id = "ch04"
    asr_file = "cues-ch02_04-asr.json"
    word_cues = WORD_CUES
    CAMERA_FOCUS_PUSHES = {
        "S21bDinarConversion": focus(18.0, -12.0, 1.07, 0.65),
        "S28SalesNotProfit": focus(20.0, 12.0, 1.08, 0.70),
        "S29bImpossible840": focus(22.0, -14.0, 1.09, 0.70),
    }
    SHOTS = (
        s.S21TradeJump, s.S21bDinarConversion,
        s.S22OutsideTax, s.S24SocialAds,
        s.S28SalesNotProfit, s.S29TheMath,
        s.S29bImpossible840,
    )
    RETENTION_BEATS = (
        ("rehook.ch04_math_twist", "ch04.rehook_math_twist", "rehook_5m30_6m00"),
    )

    def cue_chapter_sfx(self):
        self.cue_sound("counter_tick", label="ch04.s21_trade_jump", at=self.cue_at("S21:وستمية", 3.6))
        self.cue_sound("hero_pop", label="ch04.s21b_dinar_conversion", at=self.cue_at("S21b:يساوي", 10.4))
        self.cue_sound("alert", label="ch04.s22_outside_tax", at=self.cue_at("S22:التحصيل", 19.9))
        self.cue_sound("stinger", label="ch04.rehook_math_twist", at=self.cue_at("rehook.ch04_math_twist", 29.6))
        self.cue_sound("counter_tick", label="ch04.s29_tax_math", at=self.cue_at("S29:الناتج", 42.2))
        self.cue_sound("stinger", label="ch04.s29b_impossible_840", at=self.cue_at("S29b:المستحيل", 48.0))

    def construct(self):
        self.run_standard_chapter()
        self.camera_focus_push(**self.outro_focus_kwargs())


load_cue_times = Chapter04.load_cues
