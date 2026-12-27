"""Chapter 5 animated — word-cue forced-alignment synchronisation & 3D focus push."""
from pipeline import ensure_episode_on_sys_path

ensure_episode_on_sys_path()
from chapters.anim_base import ChapterDriver, focus
from chapters import shots04_money as s4
from chapters import shots05_budget as s

WORD_CUES = [
    ("s31.sheet", "بسعر", 0.0),
    ("s31.label", "للمصارف", 1.85),
    ("s31.hero", "ألف", 3.00),
    ("s31.unit", "للدولار", 4.15),
    ("s32.ring", "قارنوا", 10.00),
    ("s32.arc", "غطى", 11.15),
    ("s32.centre", "ثمانية", 12.30),
    ("s32.other_arc", "وغير", 13.45),
    ("s32.leader", "النفطية", 14.60),
    ("s32.other", "النفطية", 15.75),
    ("s32.drop", "الإيرادات", 16.90),
    ("s33.year", "بألفين", 20.45),
    ("s33.hero", "خمسطعش", 21.60),
    ("s33.approx", "أحدعش", 22.75),
    ("s33.customs", "والكمارك", 23.90),
    ("s33b.day", "ميتين", 25.05),
    ("s33b.tax", "فالأربعة", 27.30),
    ("s33b.half", "نص", 29.55),
    ("s34.cables", "والكمارك", 32.00),
    ("s34.box", "وحدها", 33.15),
    ("s34.hero", "وتريليونين", 34.30),
    ("s34.approx", "أكثر", 35.45),
    ("s34.quay_gold", "فإذا", 36.60),
    ("s34.quay_rest", "المقصود", 37.75),
    ("S23:فرض", "فرض", 39.50),
    ("S23:ضرائب", "ضرائب", 40.80),
    ("S23:رسوم", "رسوم", 42.10),
    ("S23:بقانون", "بقانون", 43.40),
    ("S25:انفرض", "انفرض", 45.50),
    ("S25:طلب", "طلب", 46.80),
    ("S25:تنتقل", "تنتقل", 48.10),
    ("S25:المواطن", "المواطن", 49.40),
    ("S26:بائع", "بائع", 51.50),
    ("S26:ياخذ", "ياخذ", 52.80),
    ("S26:دفع", "دفع", 54.10),
    ("S26:الاستلام", "الاستلام", 55.40),
    ("S27:مية", "مية", 57.50),
    ("S27:وخمسين", "وخمسين", 58.80),
    ("S27:مليون", "مليون", 60.10),
    ("S27:توفير", "توفير", 61.40),
    ("s35.title", "نقارن", 63.50),
    ("s35.saving", "التوفير", 64.65),
    ("s35.tax", "وضريبة", 65.80),
    ("s35.baseline", "بعيد", 66.95),
    ("s35.tower", "كمارك", 68.10),
    ("s35.tower_lab", "فوگ", 69.25),
    ("cta.midroll_subscribe", "فاشتركوا من هسه حتى توصلكم المقارنة", 70.00),
    ("s36.promise", "خلصنا", 70.80),
    ("s36.useful", "ممكن", 71.95),
    ("s36.second", "للثانية", 73.10),
    ("s36.narrow", "بالتعريف", 74.25),
]


class Chapter05(ChapterDriver):
    chapter_id = "ch05"
    asr_file = "cues-ch05_07-asr.json"
    word_cues = WORD_CUES
    CAMERA_FOCUS_PUSHES = {
        "S32OilShare": focus(18.0, -12.0, 1.07, 0.65),
        "S34CustomsAlone": focus(20.0, 12.0, 1.08, 0.70),
        "S26MarketReality": focus(16.0, -10.0, 1.07, 0.65),
        "S35FarFromSecond": focus(22.0, -14.0, 1.09, 0.70),
    }
    SHOTS = (
        s.S31Accounts2025, s.S32OilShare, s.S33NonOilTotal,
        s.S33bHalfOilDay, s.S34CustomsAlone,
        s4.S23AppTaxLaw, s4.S25WhoPays, s4.S26MarketReality,
        s4.S27SavingClaim, s.S35FarFromSecond,
        s.S36WhyMinistry,
    )
    RETENTION_BEATS = (
        ("cta.midroll_subscribe", "ch05.cta_midroll_subscribe", "earned_cta"),
    )

    def cue_chapter_sfx(self):
        self.cue_sound("counter_tick", label="ch05.s31_exchange_rate", at=self.cue_at("s31.hero", 3.00))
        self.cue_sound("hero_pop", label="ch05.s32_oil_share_88", at=self.cue_at("s32.centre", 12.30))
        self.cue_sound("alert", label="ch05.s33b_half_oil_day", at=self.cue_at("s33b.half", 29.55))
        self.cue_sound("alert", label="ch05.s23_tax_by_law", at=self.cue_at("S23:بقانون", 43.40))
        self.cue_sound("stinger", label="ch05.s35_customs_tower", at=self.cue_at("s35.tower", 68.10))
        self.cue_sound("hero_pop", label="ch05.cta_midroll_subscribe", at=self.cue_at("cta.midroll_subscribe", 70.00))

    def construct(self):
        self.run_standard_chapter()
        self.camera_focus_push(**self.outro_focus_kwargs())


load_cue_times = Chapter05.load_cues
