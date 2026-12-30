"""Consolidated chapter drivers (`Chapter01`..`Chapter14`) and shared `ChapterDriver` base.

Consolidates all 14 forced-alignment chapter drivers into a single canonical module
while preserving 100% of `SyncedChapterScene` contracts, `WORD_CUES`, `CAMERA_FOCUS_PUSHES`,
`RETENTION_BEATS`, `cue_chapter_sfx()`, and `construct()` choreography.
"""


from __future__ import annotations

import functools
import sys
from pathlib import Path

EPISODE_DIR = Path(__file__).resolve().parent.parent
REPO_ROOT = EPISODE_DIR.parent.parent
for _p in (str(EPISODE_DIR), str(REPO_ROOT)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from components.sync import SyncedChapterScene


def focus(
    phi_deg: float = 18.0,
    theta_deg: float = -12.0,
    zoom: float = 1.07,
    run_time: float = 0.65,
    restore: bool = True,
) -> dict[str, float | bool]:
    """Build a declarative `CAMERA_FOCUS_PUSHES` beat specification."""
    return {
        "phi_deg": float(phi_deg),
        "theta_deg": float(theta_deg),
        "zoom": float(zoom),
        "run_time": float(run_time),
        "restore": bool(restore),
    }


def _wrap_construct_with_audio_pad(fn):
    """Wrap a chapter `construct()` so `pad_to_audio_duration()` always runs at chapter
    tail whenever `audio_duration` / `compensated_target_duration()` is configured."""
    if getattr(fn, "_audio_pad_wrapped", False):
        return fn

    @functools.wraps(fn)
    def _construct_with_pad(self, *args, **kwargs):
        result = fn(self, *args, **kwargs)
        if self.compensated_target_duration() is not None:
            self.pad_to_audio_duration()
        return result

    _construct_with_pad._audio_pad_wrapped = True
    return _construct_with_pad


class ChapterDriver(SyncedChapterScene):
    """Lean shared base class for `Chapter01`..`Chapter14`."""

    animate_mode = True
    build_dir = REPO_ROOT / "build"
    OUTRO_FOCUS: dict[str, float | bool] = {
        "zoom": 1.06,
        "phi_deg": 14.0,
        "theta_deg": -10.0,
        "run_time": 0.60,
        "restore": True,
    }
    # Declarative registry of (word_cue_key, sfx_label, beat_kind) for
    # retention re-hooks and mid-roll subscribe prompts synced to script-round36.txt.
    RETENTION_BEATS: tuple[tuple[str, str, str], ...] = ()

    def __init_subclass__(cls, **kwargs) -> None:
        super().__init_subclass__(**kwargs)
        custom_construct = cls.__dict__.get("construct")
        if callable(custom_construct):
            cls.construct = _wrap_construct_with_audio_pad(custom_construct)

    def cue_at(self, key: str, default: float) -> float:
        """Resolve a cue timestamp from `self.cue_times` with provisional fallback."""
        return float(self.cue_times.get(key, default))

    def riser_at(self, key: str, default: float, lead_s: float = 1.0) -> float:
        """Resolve a pre-impact riser start one lead-in window before `key`, clamped at 0.0s."""
        return max(0.0, self.cue_at(key, default) - float(lead_s))

    def outro_focus_kwargs(self, **overrides) -> dict[str, float | bool | str | None]:
        """Return kwargs for the chapter's closing `camera_focus_push()` call."""
        cfg: dict[str, float | bool | str | None] = {
            **self.OUTRO_FOCUS,
            "label": f"{self.chapter_id}.outro_focus",
        }
        cfg.update(overrides)
        if "max_budget" not in cfg and "next_shot_end" not in cfg:
            target_dur = self.compensated_target_duration() if hasattr(self, "compensated_target_duration") else None
            if target_dur is not None:
                cfg["next_shot_end"] = float(getattr(self, "t0", 0.0)) + float(target_dur)
            elif "respect_cue_budget" not in cfg:
                cfg["respect_cue_budget"] = False
        return cfg

    def run_standard_chapter(self) -> None:
        """Initialize forced-alignment cues, schedule chapter SFX, and run all shots."""
        self.init_cues(build_dir=self.build_dir, alignment_path=self.alignment_path)
        self.cue_chapter_sfx()
        self.run_chapter_shots(self.SHOTS)

    def construct(self) -> None:
        """Default chapter construct: run shots and pad tail to compensated audio duration."""
        self.run_standard_chapter()
        if self.compensated_target_duration() is not None:
            self.pad_to_audio_duration()


from chapters import shots01_opening as _s01
from chapters import shots02_promises as _s02
from chapters import shots03_cloud as _s03
from chapters import shots04_money as _s04
from chapters import shots05_budget as _s05
from chapters import shots06_origin as _s06
from chapters import shots07_boycott as _s07
from chapters import shots08_structure as _s08
from chapters import shots09_science as _s09
from chapters import shots10_obstacles as _s10
from chapters import shots11_data as _s11
from chapters import shots12_supporters as _s12
from chapters import shots13_gtmi as _s13
from chapters import shots14_tests as _s14


CH01_WORD_CUES = [
    ('s01.plate', 'معاملتك وفلوسك', 0.00),
    ('s01.iraq_pass', 'بوعود عراق باس', 4.50),
    ('s01.cloud', 'الحوسبة السحابية', 5.80),
    ('s01.google_cloud', 'كوكل كلاود', 7.80),
    ('s01.loop', 'تخلصك من', 8.90),
    ('s01.out', 'الورق', 9.70),
    ('s03.plate', 'لو رسوم يدعمها', 10.60),
    ('s03.q', 'ترفع كلفة التوصيل', 11.70),
    ('s03.lab', 'مناصب ومخصصات جديدة', 13.80),
    ('s03.out', 'هيام الياسري', 16.70),
    ('s05.plate', 'مقياس نضج الحكومة الرقمية', 20.60),
    ('s05.iraq.name', 'العراق', 22.40),
    ('s05.iraq.value', 'أقل من النصف', 23.20),
    ('s05.out', 'من مية', 24.80),
    ('s06.plate', 'انولدت الكتابة', 26.00),
    ('s06.clay', 'ألواح الطين', 27.20),
    ('s06.now', 'الدولة الرقمية', 33.20),
    ('s06.tag', 'بلا مصدر رسمي منشور', 34.50),
    ('s06.out', 'منو يستفيد', 38.40),
    ('s04.plate', 'الوزير محمد الدراجي', 39.50),
    ('s04.hero', 'الثانية بعد النفط', 45.20),
    ('s04.unit', 'بالمدخلات المالية', 46.80),
    ('s04.out', 'وبأي سنة', 50.80),
    ('s02.plate', 'الوزارة قائمة', 51.80),
    ('s02.doc', 'بقرار نيابي وقرار مجلس وزراء', 53.30),
    ('s02.hero', 'بلا قانون خاص منشور', 55.60),
    ('s02.beat1', 'نختبرها بثلاثة اختبارات', 60.50),
    ('s02.beat2', 'ونمر على أهدافها الأربعة', 66.50),
    ('s02.beat3', 'وقبل الحكم نسمع المؤيدين', 69.80),
    ('s02.out', 'أحمد كاظم', 73.50),
    ('s07.plate', 'البرلمان صوّت عليها', 74.80),
    ('s07.keep', 'الاقتصاد الرقمي والحوكمة', 78.00),
    ('s07.drop1', 'والعلوم', 79.40),
    ('s07.drop2', 'والتكنولوجيا', 80.30),
    ('s07.beat1', 'من الطين إلى النور', 85.50),
    ('s07.beat2', 'بلا مصدر رسمي منشور', 90.50),
    ('s07.q', 'والاسم مو زينة', 95.50),
    ('s07.out', 'صلاحياتها وكلفتها', 99.80),
    ('s08.plate', 'هاي الأهداف', 101.20),
    ('s08.beat1', 'وتوطين البيانات بسحابة وطنية', 106.50),
    ('s08.citizen', 'حماية بيانات المواطن', 111.80),
    ('s08.path', 'مو هدف رابع', 115.50),
    ('s08.door', 'توطين البيانات', 118.20),
    ('s08.out', 'والحوكمة', 119.20),
]


class Chapter01(ChapterDriver):
    opening_mode = True
    chapter_id = "ch01"
    asr_file = "cues-ch01-asr.json"
    word_cues = CH01_WORD_CUES
    CAMERA_FOCUS_PUSHES = {
        "S05Gtmi": focus(20.0, 12.0, 1.08, 0.70),
        "S02NoLaw": focus(16.0, -10.0, 1.07, 0.65),
        "S07NameShrink": focus(16.0, 10.0, 1.06, 0.65),
        "S08FourGoals": focus(18.0, -12.0, 1.07, 0.65),
    }
    SHOTS = (
        _s01.S01Hook, _s01.S03ExpansionCost, _s01.S05Gtmi, _s01.S06Title,
        _s01.S04SecondAfterOil, _s01.S02NoLaw, _s01.S07NameShrink, _s01.S08FourGoals,
    )
    RETENTION_BEATS = (
        ("s01.loop", "ch01.rehook_opening_loop", "opening_hook"),
    )

    def cue_chapter_sfx(self):
        self.cue_sound("tension_riser", gain_db=-21.0, label="ch01.tension_opening_loop", at=self.riser_at("s01.loop", 8.90))
        self.cue_sound("stinger", label="ch01.rehook_opening_loop", at=self.cue_at("s01.loop", 8.90))
        self.cue_sound("counter_tick", label="ch01.s05_gtmi_score", at=self.cue_at("s05.iraq.value", 23.20))
        self.cue_sound("hero_pop", label="ch01.s04_money_at_stake", at=self.cue_at("s04.hero", 45.20))
        self.cue_sound("sub_drop", gain_db=-20.5, label="ch01.sub_drop_no_law_590", at=self.cue_at("s02.hero", 55.60))
        self.cue_sound("alert", label="ch01.s02_no_law_590", at=self.cue_at("s02.hero", 55.60))
        self.cue_sound("tension_swell", gain_db=-21.0, label="ch01.tension_name_shrink", at=self.riser_at("s07.drop1", 79.40))
        self.cue_sound("stinger", label="ch01.s07_name_shrink", at=self.cue_at("s07.drop1", 79.40))
        self.cue_sound("transition", label="ch01.s08_four_goals_exit", at=self.cue_at("s08.door", 118.20))

    def construct(self):
        self.run_standard_chapter()
        self.camera_focus_push(**self.outro_focus_kwargs(zoom=1.05, phi_deg=12.0, theta_deg=-8.0))


CH02_WORD_CUES = [
    ('S09:الاستعداد', 'الاستعداد', 6.55),
    ('S09:لإطلاقه', 'لإطلاقه', 7.35),
    ('S09:خدمات', 'خدمات', 8.57),
    ('S10:وقبله', 'وقبله', 11.49),
    ('S10:بوابة', 'بوابة', 12.29),
    ('S12:نيسان', 'بنيسان', 16.43),
    ('S12:ألف', 'لألف', 18.85),
    ('S12:خدماتها', 'وخمسين', 22.58),
    ('S12:اليوم', 'اليوم', 25.91),
    ('S11:إلكترونية', 'إلكترونية', 28.33),
    ('S11:ورقية', 'والمركز', 32.47),
    ('S13:الاسم', 'ألفين', 37.00),
    ('S13:نفسه', 'نفسه', 41.14),
    ('S13:انستعمل', 'هالنقل', 41.94),
    ('S13:كورونا', 'يحتاج', 42.86),
    ('S13:شهاداتها', 'إعلان', 44.06),
    ('S14:فالاختبار', 'فالاختبار', 44.87),
    ('S14:عراق', 'عراق', 45.67),
    ('S14:يوحّد', 'يوحّد', 46.47),
    ('S14:لو', 'لو', 47.27),
    ('S14:يكررها', 'يكررها', 48.07),
    ('rehook.ch02_zero_cash', 'بس السؤال الأهم بعده جاي', 54.75),
    ('S14:beat1', 'وأغلب الفلوس', 60.90),
    ('S15:الهدف', 'الهدف', 67.16),
    ('S15:صفر', 'صفر', 67.96),
    ('S15:نقد', 'نقد', 68.76),
    ('S15:بالحرف', 'إصدار', 69.98),
    ('S15:تقليل', 'المركزي', 71.59),
    ('S16:تقني', 'تقني', 73.31),
    ('S16:الدينار', 'الدينار', 79.05),
    ('S16:الإلكتروني', 'الإلكتروني', 79.85),
    ('S16:البنك', 'إصدار', 81.47),
    ('S16:المركزي', 'مو', 83.59),
    ('S17:أيلول', 'أيلول', 85.61),
    ('S17:حوالي', 'حوالي', 88.53),
    ('S17:أربعة', 'أربعة', 89.33),
    ('S17:وتسعين', 'وتسعين', 90.13),
    ('S17:العملة', 'العملة', 90.93),
    ('S17:المصدرة', 'المصدرة', 91.73),
    ('S17:التداول', 'التداول', 94.28),
    ('S17:tail1', 'جبير للتعامل', 99.22),
]


class Chapter02(ChapterDriver):
    chapter_id = "ch02"
    asr_file = "cues-ch02_04-asr.json"
    word_cues = CH02_WORD_CUES
    CAMERA_FOCUS_PUSHES = {
        "S12Total1048": focus(18.0, -12.0, 1.07, 0.65),
        "S14UnifyOrRepeat": focus(16.0, 10.0, 1.06, 0.65),
        "S15ZeroCash": focus(20.0, 14.0, 1.08, 0.70),
        "S17Cash94": focus(22.0, -14.0, 1.09, 0.70),
    }
    SHOTS = (
        _s02.S09IraqPass, _s02.S10UrExisting, _s02.S12Total1048, _s02.S11Counting,
        _s02.S13SameName, _s02.S14UnifyOrRepeat, _s02.S15ZeroCash, _s02.S16DigitalDinar,
        _s02.S17Cash94,
    )
    RETENTION_BEATS = (
        ("rehook.ch02_zero_cash", "ch02.rehook_zero_cash", "rehook_2m30_3m00"),
    )

    def cue_chapter_sfx(self):
        self.cue_sound("hero_pop", label="ch02.s09_iraq_pass", at=self.cue_at("S09:الاستعداد", 6.55))
        self.cue_sound("counter_tick", label="ch02.s12_total_1048", at=self.cue_at("S12:ألف", 18.85))
        self.cue_sound("alert", label="ch02.s14_unify_or_repeat", at=self.cue_at("S14:يوحّد", 46.47))
        self.cue_sound("tension_riser", gain_db=-21.0, label="ch02.riser_zero_cash", at=self.riser_at("rehook.ch02_zero_cash", 54.75))
        self.cue_sound("stinger", label="ch02.rehook_zero_cash", at=self.cue_at("rehook.ch02_zero_cash", 54.75))
        self.cue_sound("stinger", label="ch02.s15_zero_cash", at=self.cue_at("S15:صفر", 67.96))
        self.cue_sound("sub_drop", gain_db=-20.5, label="ch02.sub_drop_cash_94", at=self.cue_at("S17:وتسعين", 90.13))
        self.cue_sound("counter_tick", label="ch02.s17_cash_94", at=self.cue_at("S17:وتسعين", 90.13))

    def construct(self):
        self.run_standard_chapter()
        self.camera_focus_push(**self.outro_focus_kwargs())


CH03_WORD_CUES = [
    ('S18:توطين', 'توطين', 0.78),
    ('S18:البيانات', 'البيانات', 1.94),
    ('S18:داخل', 'داخل', 8.25),
    ('S18:البلد', 'البلد', 9.05),
    ('S18:سحابة', 'إرم', 10.68),
    ('S18:حماية', 'الرقمي', 13.01),
    ('S19:انفتح', 'وبثلاثة', 15.06),
    ('S19:وعشرين', 'وعشرين', 15.86),
    ('S19:مذكرة', 'اجتمع', 17.77),
    ('S19:وطنية', 'الوزير', 18.57),
    ('rehook.ch03_google_reality', 'ويا مدير كوكل', 19.37),
    ('S19b:اجتمع', 'الإقليمي', 20.17),
    ('S19b:كوكل', 'ويا Commercis', 21.37),
    ('S19b:Commercis', 'Commercis', 22.17),
    ('S19b:مذكرة', 'مذكرة', 26.52),
    ('S19b:beat1', 'والطلب وحده', 31.28),
    ('S19b:وقّعت', 'وقّعت', 35.65),
    ('S19b:beat2', 'ومركز بيانات', 40.02),
    ('S19b:استعداد', 'استعدادها', 44.01),
    ('S19b:مشتغل', 'مشتغل', 47.21),
    ('S19b:ملزماً', 'ملزماً', 48.01),
    ('S20:تكملون', 'تكملون', 50.81),
    ('S20:الموجود', 'الموجود', 51.61),
    ('S20:خط ثاني بصفّه؟', 'خط ثاني بصفّه؟', 52.41),
    ('S20:يملك', 'يملك', 54.69),
]


class Chapter03(ChapterDriver):
    chapter_id = "ch03"
    asr_file = "cues-ch02_04-asr.json"
    word_cues = CH03_WORD_CUES
    CAMERA_FOCUS_PUSHES = {
        "S18CloudPromise": focus(18.0, -12.0, 1.07, 0.65),
        "S19CloudExists": focus(16.0, -10.0, 1.06, 0.65),
        "S19bGoogleCommerce": focus(20.0, 12.0, 1.08, 0.70),
        "S20CloudQuestion": focus(16.0, -10.0, 1.07, 0.65),
    }
    SHOTS = (
        _s03.S18CloudPromise, _s03.S19CloudExists, _s03.S19bGoogleCommerce,
        _s03.S20CloudQuestion,
    )
    RETENTION_BEATS = (
        ("rehook.ch03_google_reality", "ch03.rehook_google_reality", "rehook_4m00"),
    )

    def cue_chapter_sfx(self):
        self.cue_sound("hero_pop", label="ch03.s18_data_localization", at=self.cue_at("S18:توطين", 0.78))
        self.cue_sound("transition", label="ch03.s19_national_cloud", at=self.cue_at("S19:مذكرة", 17.77))
        self.cue_sound("tension_riser", gain_db=-21.0, label="ch03.riser_google_reality", at=self.riser_at("rehook.ch03_google_reality", 19.37))
        self.cue_sound("stinger", label="ch03.rehook_google_reality", at=self.cue_at("rehook.ch03_google_reality", 19.37))
        self.cue_sound("tension_swell", gain_db=-21.0, label="ch03.tension_nonbinding_mou", at=self.riser_at("S19b:ملزماً", 48.01))
        self.cue_sound("alert", label="ch03.s19b_nonbinding_mou", at=self.cue_at("S19b:ملزماً", 48.01))
        self.cue_sound("riser", gain_db=-21.5, label="ch03.riser_ownership_question", at=self.riser_at("S20:يملك", 54.69))
        self.cue_sound("stinger", label="ch03.s20_ownership_question", at=self.cue_at("S20:يملك", 54.69))

    def construct(self):
        self.run_standard_chapter()
        self.camera_focus_push(**self.outro_focus_kwargs(theta_deg=8.0))


CH04_WORD_CUES = [
    ('S21:lead1', 'الهدف الرابع', 0.30),
    ('S21:lead2', 'تشرين الأول', 5.48),
    ('S21:أربعة', 'أربعة', 8.25),
    ('S21:خمسة', 'خمسة', 12.22),
    ('S21:beat1', 'الرقم بوكالة', 15.89),
    ('S21:وستمية', 'وستمية', 19.55),
    ('S21b:الأرجح', 'الأرجح', 21.72),
    ('S21b:بالدينار', 'بالدينار', 22.52),
    ('S21b:ألف', 'ألف', 26.96),
    ('S21b:يساوي', 'يساوي', 27.85),
    ('S21b:ثلاثة', 'ثلاثة', 28.76),
    ('S21b:beat1', 'بعدين خمسة', 33.39),
    ('S21b:beat2', 'الأول بلا', 37.96),
    ('S21b:beat3', 'ثبّتوا العملة', 42.52),
    ('S22:عملياتها', 'عملياتها', 47.08),
    ('S22:مراكز', 'مراكز', 48.06),
    ('S22:خارج', 'خارج', 48.95),
    ('S22:البلاد', 'البلاد', 49.75),
    ('S22:التحصيل', 'التحصيل', 50.55),
    ('S24:إعلانات', 'إعلانات', 52.62),
    ('S24:ميديا', 'ميديا', 53.42),
    ('S24:beat1', 'توك ويوتيوب', 57.78),
    ('S24:بلا', 'بلا', 62.13),
    ('S24:مكاتب', 'مكاتب', 62.93),
    ('S24:لبرّا', 'لبرّا', 67.29),
    ('rehook.ch04_math_twist', 'ولحد التسجيل ما ظهر تعريف', 68.50),
    ('S24:beat2', 'لو نشاط', 71.63),
    ('S24:beat2c', 'وهنا تنفتح المفاجأة', 75.50),
    ('S24:beat3', 'رقم معلن', 83.22),
    ('S24:beat4', 'وبعدها نشوف', 91.08),
    ('S24:beat5', 'نختبر أضيق', 98.39),
    ('S28:خمسة', 'خمسة', 105.71),
    ('S28:مو', 'مو', 108.48),
    ('S28:أرباح', 'أرباح', 109.28),
    ('S28:صافي', 'وحدة', 111.37),
    ('S29:خمسة', 'بإيرادات', 113.04),
    ('S29:هامش', 'هامش', 115.23),
    ('S29:ضريبة', 'قاعدة', 121.46),
    ('S29:الناتج', 'الناتج', 127.11),
    ('S29:مليون', 'مليون', 128.77),
    ('S29:عشرين', 'عشرين', 130.58),
    ('S29b:المستحيل', 'المستحيل', 139.54),
    ('S29b:ثمانمية', 'ثمانمية', 140.65),
    ('S29b:beat1', 'مو توقع', 147.42),
    ('S29b:beat2', 'على نسبة', 154.17),
    ('S29b:أقل', 'أقل', 160.94),
]


class Chapter04(ChapterDriver):
    chapter_id = "ch04"
    asr_file = "cues-ch02_04-asr.json"
    word_cues = CH04_WORD_CUES
    CAMERA_FOCUS_PUSHES = {
        "S21bDinarConversion": focus(18.0, -12.0, 1.07, 0.65),
        "S22OutsideTax": focus(16.0, 10.0, 1.06, 0.65),
        "S24SocialAds": focus(18.0, -10.0, 1.07, 0.65),
        "S28SalesNotProfit": focus(20.0, 12.0, 1.08, 0.70),
        "S29bImpossible840": focus(22.0, -14.0, 1.09, 0.70),
    }
    SHOTS = (
        _s04.S21TradeJump, _s04.S21bDinarConversion,
        _s04.S22OutsideTax, _s04.S24SocialAds,
        _s04.S28SalesNotProfit, _s04.S29TheMath,
        _s04.S29bImpossible840,
    )
    RETENTION_BEATS = (
        ("rehook.ch04_math_twist", "ch04.rehook_math_twist", "rehook_5m30_6m00"),
    )

    def cue_chapter_sfx(self):
        self.cue_sound("counter_tick", label="ch04.s21_trade_jump", at=self.cue_at("S21:وستمية", 19.55))
        self.cue_sound("hero_pop", label="ch04.s21b_dinar_conversion", at=self.cue_at("S21b:يساوي", 27.85))
        self.cue_sound("alert", label="ch04.s22_outside_tax", at=self.cue_at("S22:التحصيل", 50.55))
        self.cue_sound("tension_riser", gain_db=-21.0, label="ch04.riser_math_twist", at=self.riser_at("rehook.ch04_math_twist", 68.50))
        self.cue_sound("stinger", label="ch04.rehook_math_twist", at=self.cue_at("rehook.ch04_math_twist", 68.50))
        self.cue_sound("counter_tick", label="ch04.s29_tax_math", at=self.cue_at("S29:الناتج", 127.11))
        self.cue_sound("sub_drop", gain_db=-20.5, label="ch04.sub_drop_impossible_840", at=self.cue_at("S29b:المستحيل", 139.54))
        self.cue_sound("stinger", label="ch04.s29b_impossible_840", at=self.cue_at("S29b:المستحيل", 139.54))

    def construct(self):
        self.run_standard_chapter()
        self.camera_focus_push(**self.outro_focus_kwargs())


CH05_WORD_CUES = [
    ('s32.ring', 'قارنوا', 0.00),
    ('s32.arc', 'غطى', 1.96),
    ('s32.centre', 'ثمانية', 2.76),
    ('s32.drop', 'الإيرادات', 4.31),
    ('s32.other_arc', 'وغير', 6.38),
    ('s32.leader', 'النفطية', 7.18),
    ('s32.other', 'خمسطعش', 7.98),
    ('s31.sheet', 'وبسعر', 8.78),
    ('s31.label', 'للمصارف', 9.62),
    ('s31.hero', 'ألف', 10.79),
    ('s31.unit', 'للدولار', 12.36),
    ('s33.year', 'غير', 13.16),
    ('s33.hero', 'أحدعش', 13.96),
    ('s33.approx', 'مليار', 14.76),
    ('s33.customs', 'المستحيل', 17.17),
    ('s33.beat1', 'النفط', 22.76),
    ('s33b.day', 'ميتين', 26.40),
    ('s33b.tax', 'فالأربعة', 28.75),
    ('s33b.beat1', 'أقل من', 33.17),
    ('s33b.half', 'نص', 37.58),
    ('rehook.ch05_customs_reality', 'واحد ونص بالمية', 38.38),
    ('s34.cables', 'والكمارك', 39.18),
    ('s34.box', 'وحدها', 39.98),
    ('s34.hero', 'وتريليونين', 42.00),
    ('s34.approx', 'أكثر', 46.42),
    ('s34.quay_gold', 'فإذا', 48.48),
    ('s34.quay_rest', 'المقصود', 49.28),
    ('s34.beat1', 'يتجاوز الكمارك', 54.47),
    ('s34.beat2', 'مفيد', 59.67),
    ('s34.threshold', 'الكمارك', 65.26),
    ('S23:فرض', 'فرض', 70.46),
    ('S23:ضرائب', 'ضرائب', 76.84),
    ('S23:رسوم', 'رسوم', 77.64),
    ('S23:بقانون', 'بقانون', 83.71),
    ('S25:انفرض', 'انفرض', 88.13),
    ('S25:طلب', 'طلب', 89.30),
    ('S25:تنتقل', 'تنتقل', 90.10),
    ('S25:المواطن', 'المواطن', 92.55),
    ('S26:بائع', 'بائع', 98.92),
    ('S26:ياخذ', 'ياخذ', 100.10),
    ('S26:دفع', 'دفع', 100.90),
    ('S26:الاستلام', 'الاستلام', 101.70),
    ('S26:beat1', 'عن الوزير', 106.08),
    ('S26:beat2', 'وبعشرة كانون', 111.29),
    ('S27:مية', 'مية', 116.09),
    ('S27:وخمسين', 'وخمسين', 116.89),
    ('S27:مليون', 'مليون', 117.69),
    ('S27:beat1', 'وحدة', 121.29),
    ('S27:توفير', 'توفير', 125.71),
    ('s35.title', 'نقارن', 129.34),
    ('s35.saving', 'التوفير', 130.91),
    ('s35.tax', 'وضريبة', 134.15),
    ('s35.baseline', 'بعيد', 138.57),
    ('s35.tower', 'كمارك', 139.75),
    ('s35.tower_lab', 'فوك', 141.42),
    ('s35.beat1', 'تنحسب', 145.73),
    ('cta.midroll_subscribe', 'فاشتركوا من هسه حتى توصلكم المقارنة', 150.25),
    ('s36.promise', 'خلصنا', 154.17),
    ('s36.useful', 'ممكن', 155.45),
    ('s36.second', 'للثانية', 157.41),
    ('s36.narrow', 'بالتعريف', 158.59),
]


class Chapter05(ChapterDriver):
    chapter_id = "ch05"
    asr_file = "cues-ch05_07-asr.json"
    word_cues = CH05_WORD_CUES
    CAMERA_FOCUS_PUSHES = {
        "S32OilShare": focus(18.0, -12.0, 1.07, 0.65),
        "S33bHalfOilDay": focus(18.0, 10.0, 1.07, 0.65),
        "S34CustomsAlone": focus(20.0, 12.0, 1.08, 0.70),
        "S23AppTaxLaw": focus(16.0, -10.0, 1.06, 0.65),
        "S26MarketReality": focus(16.0, -10.0, 1.07, 0.65),
        "S35FarFromSecond": focus(22.0, -14.0, 1.09, 0.70),
        "S36WhyMinistry": focus(16.0, 10.0, 1.06, 0.65),
    }
    SHOTS = (
        _s05.S32OilShare, _s05.S31ExchangeRate1310, _s05.S33NonOilTotal,
        _s05.S33bHalfOilDay, _s05.S34CustomsAlone,
        _s04.S23AppTaxLaw, _s04.S25WhoPays, _s04.S26MarketReality,
        _s04.S27SavingClaim, _s05.S35FarFromSecond,
        _s05.S36WhyMinistry,
    )
    RETENTION_BEATS = (
        ("rehook.ch05_customs_reality", "ch05.rehook_customs_reality", "rehook_7m30"),
        ("cta.midroll_subscribe", "ch05.cta_midroll_subscribe", "earned_cta"),
    )

    def cue_chapter_sfx(self):
        self.cue_sound("hero_pop", label="ch05.s32_oil_share_88", at=self.cue_at("s32.centre", 2.76))
        self.cue_sound("counter_tick", label="ch05.s31_exchange_rate", at=self.cue_at("s31.hero", 10.79))
        self.cue_sound("sub_drop", gain_db=-20.5, label="ch05.sub_drop_half_oil_day", at=self.cue_at("s33b.half", 37.58))
        self.cue_sound("alert", label="ch05.s33b_half_oil_day", at=self.cue_at("s33b.half", 37.58))
        self.cue_sound("tension_riser", gain_db=-21.0, label="ch05.riser_customs_reality", at=self.riser_at("rehook.ch05_customs_reality", 38.38))
        self.cue_sound("stinger", label="ch05.rehook_customs_reality", at=self.cue_at("rehook.ch05_customs_reality", 38.38))
        self.cue_sound("tension_swell", gain_db=-21.0, label="ch05.tension_tax_by_law", at=self.riser_at("S23:بقانون", 83.71))
        self.cue_sound("alert", label="ch05.s23_tax_by_law", at=self.cue_at("S23:بقانون", 83.71))
        self.cue_sound("riser", gain_db=-21.5, label="ch05.riser_customs_tower", at=self.riser_at("s35.tower", 139.75))
        self.cue_sound("stinger", label="ch05.s35_customs_tower", at=self.cue_at("s35.tower", 139.75))
        self.cue_sound("hero_pop", label="ch05.cta_midroll_subscribe", at=self.cue_at("cta.midroll_subscribe", 150.25))

    def construct(self):
        self.run_standard_chapter()
        self.camera_focus_push(**self.outro_focus_kwargs())


CH06_WORD_CUES = [
    ('s37.road', 'الاختبار الثاني', 0.39),
    ('s37.decision', 'ومنو يملك القرار والبيانات', 5.20),
    ('s37.apr', 'قرار نيابي', 10.75),
    ('s37.court_date', 'وبثلاثة عشر كانون الأول', 15.60),
    ('s37.sep', 'المحكمة الاتحادية', 19.83),
    ('s37.interest', 'الرد لأن شرط المصلحة', 23.80),
    ('s37.jun', 'للمادة ستة وثمانين', 28.62),
    ('s37.const_law', 'تشكيل الوزارات ووظائفها', 31.80),
    ('s37.revenue_q', 'ومنو يجمع الإيراد', 37.50),
    ('s37.oct', 'خلال ثلاثة أشهر', 43.76),
    ('s37.no_start', 'فما نحسب شكد مر', 48.20),
    ('s38.beat0', 'مو موعد قانوني ملزم', 52.50),
    ('s38.adviser', 'قصة الدراسة', 57.35),
    ('s38.beat1', 'دراسة معمقة أخذت', 62.00),
    ('s38.idea', 'الفكرة بدت', 69.26),
    ('s38.overlap', 'ثلاث مراحل ممكنة', 76.11),
    ('s38.badge', 'ما انشرحت لليوم', 79.23),
    ('s39.feasibility', 'دراسة الجدوى بحزيران', 80.89),
    ('s39.beat1', 'وأوصت بجهة متخصصة', 86.00),
    ('s39.hero', 'مية وتلاثة وتلاثين صفحة', 93.20),
    ('s39.reported', 'بلا وثيقة منشورة', 94.86),
    ('s39.two', 'إذا جانتا وثيقتين', 98.77),
    ('s39.verify', 'طريق التحقق', 100.82),
    ('s40.darraji', 'الدراجي يكول', 106.00),
    ('s40.right_words', 'قرار اقتصادي', 108.06),
    ('s40.beat1', 'وكالة الأنباء العراقية نقلت', 112.80),
    ('s40.left_words', 'رياض التميمي', 117.14),
    ('s40.vs', 'الحقيبة راحت لكتلة خدمات', 118.41),
    ('s41.thread_r', 'والروايتان ممكن يجتمعان', 123.59),
    ('s41.right', 'تحضير بدأ', 124.76),
    ('s41.thread_l', 'وتخصيص الحقيبة', 126.82),
    ('s41.left', 'تحالف خدمات', 129.94),
    ('s41.knot', 'هيئته القيادية', 131.21),
    ('s41.verdict', 'سؤال التخصيص مشروع', 134.73),
    ('rehook.ch06_budget_stakes', 'ورواية التخصيص', 136.00),
    ('s42.box', 'ولادة الوزارة', 141.96),
    ('s42.check', 'يمس الموازنة مباشرة', 143.91),
    ('s42.vote', 'قاطعت الجلسة', 147.92),
    ('s42.minister', 'بيوم التصويت', 148.72),
    ('s43.name', 'ومنو يقودها', 149.58),
    ('s43.reconstruction', 'وزير سابق للإعمار', 151.14),
    ('s43.industry', 'وزير للصناعة', 154.76),
    ('s43.beat1', 'التصنيع الحربي من ألفين', 159.50),
    ('s43.beat2', 'ألغت المحكمة الاتحادية', 164.00),
    ('s43.masters', 'وعنده ماجستير', 169.12),
    ('s43.beat3', 'حسب ملف الترشيح', 173.50),
    ('s44.digital', 'بالأمن السيبراني والبوابات الذكية', 177.81),
    ('s44.military', 'مستشار فني لرئيس الوزراء', 179.87),
    ('s44.sudani_term', 'السوداني من تشرين الثاني', 184.00),
    ('s44.overlap_story', 'بداية النقاش من رواية', 188.50),
    ('s44.adviser', 'تداخلت ويا بدايتها', 192.67),
    ('s44.verdict', 'خلفية تقنية', 199.41),
    ('s44.tail1', 'الفريق الفني اللي وياه', 205.47),
]


class Chapter06(ChapterDriver):
    chapter_id = "ch06"
    asr_file = "cues-ch05_07-asr.json"
    word_cues = CH06_WORD_CUES
    CAMERA_FOCUS_PUSHES = {
        "S37Timeline": focus(16.0, -10.0, 1.06, 0.65),
        "S38Overlap": focus(16.0, 10.0, 1.06, 0.65),
        "S39Study133": focus(18.0, -12.0, 1.07, 0.65),
        "S40TwoStories": focus(16.0, 10.0, 1.06, 0.65),
        "S42VoteFirstMinister": focus(20.0, 14.0, 1.08, 0.70),
        "S44CvVerdict": focus(16.0, -10.0, 1.07, 0.65),
    }
    SHOTS = (
        _s06.S37Timeline, _s06.S38Overlap, _s06.S39Study133, _s06.S40TwoStories,
        _s06.S41BothExplain, _s06.S42VoteFirstMinister, _s06.S43CvMinistries,
        _s06.S44CvVerdict,
    )
    RETENTION_BEATS = (
        ("rehook.ch06_budget_stakes", "ch06.rehook_budget_stakes", "trough_turn_1"),
    )

    def cue_chapter_sfx(self):
        self.cue_sound("transition", label="ch06.s37_origin_timeline", at=self.cue_at("s37.road", 0.39))
        self.cue_sound("counter_tick", label="ch06.s39_study_133_pages", at=self.cue_at("s39.hero", 93.20))
        self.cue_sound("tension_swell", gain_db=-21.0, label="ch06.tension_two_stories", at=self.riser_at("s40.vs", 118.41))
        self.cue_sound("alert", label="ch06.s40_two_stories", at=self.cue_at("s40.vs", 118.41))
        self.cue_sound("riser", gain_db=-21.5, label="ch06.riser_budget_stakes", at=self.riser_at("rehook.ch06_budget_stakes", 136.00))
        self.cue_sound("stinger", label="ch06.rehook_budget_stakes", at=self.cue_at("rehook.ch06_budget_stakes", 136.00))
        self.cue_sound("hero_pop", label="ch06.s42_parliament_vote", at=self.cue_at("s42.check", 143.91))
        self.cue_sound("sub_drop", gain_db=-20.5, label="ch06.sub_drop_cv_verdict", at=self.cue_at("s44.digital", 177.81))
        self.cue_sound("stinger", label="ch06.s44_cv_verdict", at=self.cue_at("s44.digital", 177.81))

    def construct(self):
        self.run_standard_chapter()
        self.camera_focus_push(**self.outro_focus_kwargs(theta_deg=8.0))


CH07_WORD_CUES = [
    ('s45.question', 'أعلنت', 0.77),
    ('s45.huquq', 'حقوق', 2.31),
    ('s45.ishraqa', 'وإشراقة', 3.11),
    ('s45.abshir', 'وأبشر', 3.91),
    ('s45.badr', 'بدر', 5.88),
    ('s45.independents', 'ومستقلين', 6.68),
    ('s46.table', 'اعتراض', 10.61),
    ('s46.hero', 'على', 11.41),
    ('s46.reasons', 'الحكومة', 12.21),
    ('s46.beat1', 'وحدة شاغرة', 16.49),
    ('s46.beat2', 'توسّع إداري', 20.84),
    ('s47.seats', 'حضر', 25.56),
    ('s47.present', 'ميتين', 26.36),
    ('s47.total', 'تلثمية', 28.75),
    ('s47.absent', 'ثمانية', 30.67),
    ('s48.declared', 'ثمنطعش', 33.09),
    ('s48.beat1', 'كانون', 36.94),
    ('s48.q', 'فما', 41.29),
    ('s48.absent', 'الغايبين', 42.93),
    ('rehook.ch07_cost_stakes', 'كلفة تشكيلات هاي الوزارة', 44.50),
    ('s49.door', 'لباب', 47.27),
    ('s49.door_lab', 'محاصصة', 48.07),
    ('s49.posts', 'درجات', 48.87),
    ('s49.wanted', 'تقلل', 50.35),
    ('s50.who', 'وتضبط', 51.15),
    ('s50.trunk', 'وحذّرت', 52.00),
    ('s50.beat1', 'بسبعة', 56.24),
    ('s50.beat2', 'مباشرة بالصلاحيات', 61.07),
    ('s50.branches', 'الهيكل', 65.41),
    ('s50.dept', 'الجديد', 66.21),
    ('s50.leaves', 'يولّد', 67.01),
    ('s50.section', 'خمسة', 67.81),
    ('s51.departments', 'على', 68.61),
    ('s51.dozens', 'وعشرات', 69.41),
    ('s51.over75', 'وبعض', 70.21),
    ('s51.unit', 'وسبعين', 72.06),
    ('s51.transcript', 'المؤتمر', 74.37),
    ('s52.question', 'واستشهدت', 76.02),
    ('s52.cited', 'تسعمية', 77.17),
    ('s52.circulated', 'خمسمية', 80.75),
    ('s52.beat1', 'وما نكدر', 85.09),
    ('s52.clash', 'جديدة', 89.71),
    ('s52.beat2', 'بندوة المهندسين', 94.05),
    ('s52b.start300', 'تلثمية', 98.40),
    ('s52b.to600', 'ستمية', 101.58),
    ('s52b.question', 'تشمل', 102.38),
    ('s52b.staff4000', 'أربعة', 106.69),
    ('s53.building', 'نرجع', 109.49),
    ('s53.roof', 'الوزارة', 112.19),
    ('s53.crane', 'يهم', 114.99),
    ('s53.late', 'منين', 117.30),
    ('s53.beat1', 'وهنا تدخل', 123.19),
    ('rehook.ch07_pocket_tax', 'تظهر كلفة الوزارة', 128.79),
    ('s53e.beat0', 'الرسوم على التطبيقات', 132.50),
    ('s53e.discussed', 'بخمسطعش', 133.51),
    ('s53e.statement', 'بيان', 135.83),
    ('s53e.reports', 'تقارير', 140.94),
    ('s53e.two', 'روايتان', 144.12),
    ('s53e.update', 'تأجل', 148.08),
    ('s53e.beat1', 'وعشرين', 152.42),
    ('s53b.draft', 'ما', 157.15),
    ('s53b.beat1', 'الخبير الاقتصادي', 161.88),
    ('s53b.ten', 'عشرة', 166.60),
    ('s53b.scope', 'الهاتف', 167.76),
    ('s53b.description', 'وصفها', 172.87),
    ('s53b.draft_note', 'الرسمي', 174.03),
    ('s53f.attrib', 'المرسومي', 174.90),
    ('s53f.fees', 'رسوم', 176.06),
    ('s53f.creators', 'وصناع', 177.60),
    ('s53f.norate', 'بلا', 178.47),
    ('s53c.article', 'تسعطعش', 181.56),
    ('s53c.attrib', 'استعراضه', 182.71),
    ('s53c.who', 'الوزراء', 183.58),
    ('s53c.retain', 'والاحتفاظ', 186.77),
    ('s53c.eighty', 'بثمانين', 187.57),
    ('s53c.includes', 'تشمل', 189.08),
    ('s53c.beat1', 'إلا بقانون', 194.97),
    ('s53c.beat2', 'حصتها منها', 201.34),
    ('s53d.twenty', 'عشرين', 207.22),
    ('s53d.cancelled', 'بالحقيقة', 210.41),
    ('s53d.ten', 'العشرة', 213.49),
    ('s53d.basis', 'أساس', 215.90),
    ('s53d.tail1', 'يحتاج نص', 221.40),
    ('s53d.tail2', 'بديل أخف', 226.90),
    ('s53d.tail3', 'الفلوس وحدها', 230.47),
]


class Chapter07(ChapterDriver):
    chapter_id = "ch07"
    asr_file = "cues-ch05_07-asr.json"
    word_cues = CH07_WORD_CUES
    CAMERA_FOCUS_PUSHES = {
        "S45BoycottBlocs": focus(16.0, 10.0, 1.06, 0.65),
        "S47Attendance261": focus(18.0, -12.0, 1.07, 0.65),
        "S50YasiriWarning": focus(20.0, 12.0, 1.08, 0.70),
        "S52Number950vs590": focus(18.0, -12.0, 1.08, 0.65),
        "S53PostsBeforeBudget": focus(18.0, -14.0, 1.07, 0.65),
        "S53EBudgetSessionDates": focus(16.0, 10.0, 1.06, 0.65),
        "S53BBudgetTax10": focus(18.0, -10.0, 1.07, 0.65),
        "S53FCelebrityAdFees": focus(16.0, 10.0, 1.06, 0.65),
        "S53DTax20CancelledVs10": focus(22.0, 14.0, 1.09, 0.70),
    }
    SHOTS = (
        _s07.S45BoycottBlocs, _s07.S46WhyBoycott, _s07.S47Attendance261,
        _s07.S48BoycottersVsAbsent, _s07.S49QuotaFear, _s07.S50YasiriWarning,
        _s07.S51CountingUnits, _s07.S52Number950vs590, _s07.S52bStaff300to600,
        _s07.S53PostsBeforeBudget, _s07.S53EBudgetSessionDates, _s07.S53BBudgetTax10,
        _s07.S53FCelebrityAdFees, _s07.S53CArticle19Retain80,
        _s07.S53DTax20CancelledVs10,
    )
    RETENTION_BEATS = (
        ("rehook.ch07_cost_stakes", "ch07.rehook_cost_stakes", "trough_turn_1b"),
        ("rehook.ch07_pocket_tax", "ch07.rehook_pocket_tax", "trough_turn_2"),
    )

    def cue_chapter_sfx(self):
        self.cue_sound("hero_pop", label="ch07.s45_boycott_blocs", at=self.cue_at("s45.question", 0.77))
        self.cue_sound("counter_tick", label="ch07.s47_attendance_261", at=self.cue_at("s47.present", 26.36))
        self.cue_sound("riser", gain_db=-21.0, label="ch07.riser_cost_stakes", at=self.riser_at("rehook.ch07_cost_stakes", 44.50))
        self.cue_sound("stinger", label="ch07.rehook_cost_stakes", at=self.cue_at("rehook.ch07_cost_stakes", 44.50))
        self.cue_sound("tension_swell", gain_db=-21.0, label="ch07.tension_yasiri_warning", at=self.riser_at("s50.trunk", 52.00))
        self.cue_sound("alert", label="ch07.s50_yasiri_warning", at=self.cue_at("s50.trunk", 52.00))
        self.cue_sound("counter_tick", label="ch07.s52_number_clash", at=self.cue_at("s52.cited", 77.17))
        self.cue_sound("tension_riser", gain_db=-21.0, label="ch07.riser_pocket_tax", at=self.riser_at("rehook.ch07_pocket_tax", 128.79))
        self.cue_sound("stinger", label="ch07.rehook_pocket_tax", at=self.cue_at("rehook.ch07_pocket_tax", 128.79))
        self.cue_sound("sub_drop", gain_db=-20.5, label="ch07.sub_drop_article19_retain80", at=self.cue_at("s53c.eighty", 187.57))
        self.cue_sound("alert", label="ch07.s53c_article19_retain80", at=self.cue_at("s53c.eighty", 187.57))
        self.cue_sound("stinger", label="ch07.s53d_tax_20_vs_10", at=self.cue_at("s53d.cancelled", 210.41))

    def construct(self):
        self.run_standard_chapter()
        self.camera_focus_push(**self.outro_focus_kwargs())


CH08_WORD_CUES = [
    ('s54.lead1', 'انتقل إلها', 0.39),
    ('s54.from_zero', 'الصفر', 4.67),
    ('s54.five_entities', 'خمس جهات', 9.05),
    ('s54.beat1', 'الذكاء الاصطناعي', 14.21),
    ('s54.beat2', 'والخامسة هيئة', 19.09),
    ('s54.beat3', 'ويا كل', 23.75),
    ('s55.seven_fields', 'سبع دوائر', 28.92),
    ('s55.work_fields', 'مجالات عمل', 31.74),
    ('s55.beat1', 'وملاك وميزانية', 36.90),
    ('s55.three_groups', 'والحوكمة', 42.17),
    ('s55.beat2', 'والكتاب المنقول', 46.94),
    ('rehook.ch08_turning_point', 'وهنا نوصل لأكبر نقطة تحوّل بالقصة كلها', 52.10),
    ('s55.beat3', 'البحث العلمي', 57.08),
    ('s55.beat4', 'ملاك منشور', 62.19),
    ('s56.company', 'الشركة العامة', 67.29),
    ('s56.industry', 'شنو', 68.95),
    ('s57.staff', 'تنتقل', 70.12),
    ('s57.assets', 'وأصولها', 70.92),
    ('s59.pm_office', 'الأول', 74.89),
    ('s59.nsa', 'لتجهيز', 79.27),
    ('s60.transferred', 'نقل', 83.27),
    ('s61.one_roof', 'بسقف واحد', 87.26),
    ('s62.disappeared', 'إذا', 88.43),
    ('s62.science_tech', 'واضحة', 89.23),
    ('s65.not_cosmetic', 'إذا', 90.03),
    ('s65.link', 'جهة', 93.59),
    ('s65.beat1', 'العلوم هو', 99.53),
    ('s65.beat2', 'وهنا أزمة', 104.30),
]


class Chapter08(ChapterDriver):
    chapter_id = "ch08"
    asr_file = "cues-ch08_10-asr.json"
    word_cues = CH08_WORD_CUES
    CAMERA_FOCUS_PUSHES = {
        "S54NotFromZero": focus(18.0, -10.0, 1.07, 0.65),
        "S55SevenDirectorates": focus(24.0, -15.0, 1.08, 0.70),
        "S56TheCompany": focus(20.0, 14.0, 1.07, 0.65),
        "S62NameShrunk": focus(18.0, -12.0, 1.07, 0.65),
    }
    SHOTS = (
        _s08.S54NotFromZero, _s08.S55SevenDirectorates, _s08.S56TheCompany,
        _s08.S57TransferScope, _s08.S59WhereFrom, _s08.S60StandaloneOrMerged,
        _s08.S61ToolsExisted, _s08.S62NameShrunk, _s08.S65NotCosmetic,
    )
    RETENTION_BEATS = (
        ("rehook.ch08_turning_point", "ch08.rehook_turning_point", "trough_turn_3"),
    )

    def cue_chapter_sfx(self):
        self.cue_sound("hero_pop", label="ch08.s54_five_entities", at=self.cue_at("s54.five_entities", 9.05))
        self.cue_sound("counter_tick", label="ch08.s55_seven_fields", at=self.cue_at("s55.seven_fields", 28.92))
        self.cue_sound("riser", gain_db=-21.5, label="ch08.riser_turning_point", at=self.riser_at("rehook.ch08_turning_point", 52.10))
        self.cue_sound("stinger", label="ch08.rehook_turning_point", at=self.cue_at("rehook.ch08_turning_point", 52.10))
        self.cue_sound("transition", label="ch08.s56_general_company", at=self.cue_at("s56.company", 67.29))
        self.cue_sound("sub_drop", gain_db=-20.5, label="ch08.sub_drop_science_disappeared", at=self.cue_at("s62.disappeared", 88.43))
        self.cue_sound("alert", label="ch08.s62_science_disappeared", at=self.cue_at("s62.disappeared", 88.43))
        self.cue_sound("stinger", label="ch08.s65_not_cosmetic", at=self.cue_at("s65.not_cosmetic", 90.03))

    def construct(self):
        self.run_standard_chapter()
        self.camera_focus_push(**self.outro_focus_kwargs())


CH09_WORD_CUES = [
    ('s66.no_explanation', 'وزارة للعلوم والتكنولوجيا', 1.21),
    ('s67.founded_2003', 'ألفين وتلاثة', 2.82),
    ('s68.merged_2015', 'اندمجت', 4.14),
    ('s68.higher_ed', 'التعليم العالي', 4.94),
    ('s68.beat1', 'وقتها', 10.29),
    ('s69.nine_years', 'تسع سنين', 15.63),
    ('s70.law17', 'قانون سبعطعش', 16.84),
    ('s70.authority', 'هيئة البحث العلمي', 23.91),
    ('s71.four_thousand', 'أربعة آلاف', 28.85),
    ('s71.beat1', 'مختلفين', 34.60),
    ('s71.beat2', 'قرار بنقل', 40.35),
    ('s72.protests', 'بمظاهرات', 46.09),
    ('s72.jadriya', 'بالجادرية', 46.89),
    ('s72.beat1', 'بعدها أصدر', 51.95),
    ('s72.beat2', 'وامتيازات المنقولين', 56.89),
    ('s73.pm_guarantee', 'توجيه', 62.24),
    ('s73.not_law', 'مو قانون', 63.04),
    ('s74.court_case', 'طعن قضائي', 64.25),
    ('s74.how_transfer', 'شلون تنقل', 70.00),
    ('s76.research_future', 'البحث العلمي', 77.47),
    ('s76.beat1', 'يجيب ربح', 82.41),
    ('s76.beat2', 'العلوم', 86.84),
    ('s76.beat3', 'العلوم', 90.98),
    ('s76.long_term', 'طويل الأمد', 91.79),
    ('rehook.ch09_practical_wall', 'أكو مفاجأة أكبر تنتظركم بالتطبيق العملي', 95.52),
    ('s76.tail1', 'الإلكتروني من', 101.27),
    ('s76.tail2', 'يوصل', 107.42),
]


class Chapter09(ChapterDriver):
    chapter_id = "ch09"
    asr_file = "cues-ch08_10-asr.json"
    word_cues = CH09_WORD_CUES
    CAMERA_FOCUS_PUSHES = {
        "S67Founded2003": focus(18.0, -10.0, 1.07, 0.65),
        "S69NineYears": focus(18.0, -12.0, 1.07, 0.65),
        "S71FourThousand": focus(20.0, 12.0, 1.08, 0.70),
        "S74CourtCase": focus(22.0, -14.0, 1.08, 0.70),
        "S76ResearchFuture": focus(16.0, 10.0, 1.06, 0.65),
    }
    SHOTS = (
        _s09.S66NoExplanation, _s09.S67Founded2003, _s09.S68Merged2015, _s09.S69NineYears,
        _s09.S70Law17, _s09.S71FourThousand, _s09.S72Protests, _s09.S73PmGuarantee,
        _s09.S74CourtCase, _s09.S76ResearchFuture,
    )
    RETENTION_BEATS = (
        ("rehook.ch09_practical_wall", "ch09.rehook_practical_wall", "rehook_60_70"),
    )

    def cue_chapter_sfx(self):
        self.cue_sound("alert", label="ch09.s66_no_explanation", at=self.cue_at("s66.no_explanation", 1.21))
        self.cue_sound("transition", label="ch09.s67_founded_2003", at=self.cue_at("s67.founded_2003", 2.82))
        self.cue_sound("counter_tick", label="ch09.s69_nine_years", at=self.cue_at("s69.nine_years", 15.63))
        self.cue_sound("counter_tick", label="ch09.s71_four_thousand", at=self.cue_at("s71.four_thousand", 28.85))
        self.cue_sound("hero_pop", label="ch09.s72_jadriya_protests", at=self.cue_at("s72.protests", 46.09))
        self.cue_sound("tension_swell", gain_db=-21.0, label="ch09.tension_court_challenge", at=self.riser_at("s74.court_case", 64.25))
        self.cue_sound("stinger", label="ch09.s74_court_challenge", at=self.cue_at("s74.court_case", 64.25))
        self.cue_sound("tension_riser", gain_db=-21.0, label="ch09.riser_practical_wall", at=self.riser_at("rehook.ch09_practical_wall", 95.52))
        self.cue_sound("stinger", label="ch09.rehook_practical_wall", at=self.cue_at("rehook.ch09_practical_wall", 95.52))

    def construct(self):
        self.run_standard_chapter()
        self.camera_focus_push(**self.outro_focus_kwargs(theta_deg=8.0))


CH10_WORD_CUES = [
    ('rehook.ch10_peak_payoff', 'وهنا ننتقل للاختبار الأهم', 0.00),
    ('s77.beat1', 'لو لا', 4.77),
    ('s77.disconnect', 'وينقطع الاتصال', 10.33),
    ('s78.obstacles', 'اتصال المواطن', 13.54),
    ('s78.beat1', 'أول خطوة', 17.83),
    ('s78.beat2', 'عليها صدك', 22.21),
    ('s79.paper', 'تعال راجع بالورق', 26.59),
    ('s80.gateways', 'Stripe و PayPal', 31.47),
    ('s80.beat1', 'فحسابه ما', 36.25),
    ('s81.two_layers', 'الدفع بواسطة كي', 41.02),
    ('s81.beat1', 'رسمياً واحداً', 46.96),
    ('s81.qigateway', 'عمولة الدفع بواسطة كي', 52.62),
    ('s81.beat2', 'دينار', 57.68),
    ('s81.beat3', 'والربط والدعم', 62.94),
    ('s81b.sale_100k', 'بيع مية ألف', 68.11),
    ('s81c.plan_limits', 'فيبقى', 74.83),
    ('s81c.third_plan', 'التطبيق المصغّر', 80.77),
    ('s81c.beat1', 'فالكلفة الحقيقية', 86.43),
    ('rehook.ch10_real_cost', 'تعتمد على قناة البيع', 88.20),
    ('s81d.local', 'ثانياً، المحلي', 92.37),
    ('s81d.beat1', 'يكلف ألف', 98.70),
    ('s81d.beat2', 'الدفع ببطاقة', 105.15),
    ('s81d.beat3', 'المحلية', 111.03),
    ('s81d2.small', 'ثالثاً، العملية الصغيرة', 117.41),
    ('s81d2.beat1', 'العمولة صفر', 121.96),
    ('s81d2.beat2', 'بسياسة إرجاع', 126.56),
    ('s81e.alternatives', 'قنوات كي', 131.34),
    ('s81e.beat1', 'مقارنة بقية', 136.89),
    ('s82.system4', 'نظام التجارة الإلكترونية', 142.44),
    ('s82.beat1', 'المستهلك وبيانات', 147.22),
    ('s82.beat2', 'وعشرين', 152.38),
    ('s83.dispute', 'بنزاع الدفع', 157.26),
    ('s83.beat1', 'البيانات والكهرباء والتبريد والقيادة', 162.50),
    ('s83.out', 'للبيانات والقرار', 169.92),
]


class Chapter10(ChapterDriver):
    chapter_id = "ch10"
    asr_file = "cues-ch08_10-asr.json"
    word_cues = CH10_WORD_CUES
    CAMERA_FOCUS_PUSHES = {
        "S77AppBreaksDayOne": focus(16.0, 10.0, 1.06, 0.65),
        "S78ThreeObstacles": focus(18.0, -12.0, 1.07, 0.65),
        "S80GatewaysUnavailable": focus(18.0, 10.0, 1.07, 0.65),
        "S81bSaleEffect": focus(20.0, 14.0, 1.08, 0.70),
        "S81dLocal": focus(16.0, -10.0, 1.06, 0.65),
        "S81eQiMerchantChannels": focus(16.0, 10.0, 1.06, 0.65),
        "S82EcommerceSystem": focus(16.0, -10.0, 1.06, 0.65),
    }
    SHOTS = (
        _s10.S77AppBreaksDayOne, _s10.S78ThreeObstacles, _s10.S79ElectronicThenPaper,
        _s10.S80GatewaysUnavailable, _s10.S81QiGatewayFees, _s10.S81bSaleEffect,
        _s10.S81cGatewayCapMiniApp, _s10.S81dLocal, _s10.S81d2Small, _s10.S81eQiMerchantChannels,
        _s10.S82EcommerceSystem, _s10.S83NoDisputeMechanism,
    )
    RETENTION_BEATS = (
        ("rehook.ch10_peak_payoff", "ch10.rehook_peak_payoff", "peak_payoff_60_70"),
        ("rehook.ch10_real_cost", "ch10.rehook_real_cost", "rehook_ch10_cost"),
    )

    def cue_chapter_sfx(self):
        self.cue_sound("sub_drop", gain_db=-20.5, label="ch10.sub_drop_peak_payoff", at=self.cue_at("rehook.ch10_peak_payoff", 0.00))
        self.cue_sound("stinger", label="ch10.rehook_peak_payoff", at=self.cue_at("rehook.ch10_peak_payoff", 0.00))
        self.cue_sound("alert", label="ch10.s77_connection_drop", at=self.cue_at("s77.disconnect", 10.33))
        self.cue_sound("hero_pop", label="ch10.s80_gateways_blocked", at=self.cue_at("s80.gateways", 31.47))
        self.cue_sound("counter_tick", label="ch10.s81b_sale_100k_fee", at=self.cue_at("s81b.sale_100k", 68.11))
        self.cue_sound("riser", gain_db=-21.0, label="ch10.riser_real_cost", at=self.riser_at("rehook.ch10_real_cost", 88.20))
        self.cue_sound("stinger", label="ch10.rehook_real_cost", at=self.cue_at("rehook.ch10_real_cost", 88.20))
        self.cue_sound("tension_swell", gain_db=-21.0, label="ch10.tension_payment_dispute", at=self.riser_at("s83.dispute", 157.26))
        self.cue_sound("alert", label="ch10.s83_payment_dispute", at=self.cue_at("s83.dispute", 157.26))

    def construct(self):
        self.run_standard_chapter()
        self.camera_focus_push(**self.outro_focus_kwargs())


CH11_WORD_CUES = [
    ('s84.ai_ground', 'الذكاء الاصطناعي والابتكار', 1.54),
    ('s84.power', 'الكهرباء والتبريد', 8.31),
    ('s85.who_leads', 'منو يقود المنظومة', 14.21),
    ('s85.region', 'العلاقة ويا الإقليم', 20.20),
    ('s86.slogan', 'تكامل مو تداخل', 22.13),
    ('s86.sanad', 'مصطفى سند', 24.94),
    ('s86.sovereignty', 'السيادة الرقمية', 29.67),
    ('s86.beat1', 'تنظم الاتصالات والإعلام', 34.50),
    ('s87.sensitive', 'بيانات حساسة', 39.53),
    ('s87.streams', 'جغرافية', 40.69),
    ('s90.unified_app', 'بتطبيق موحد', 43.49),
    ('s88.sectoral', 'ضوابط قطاعية', 44.65),
    ('s92b.committee', 'اللجنة العليا', 51.03),
    ('s92b.framework', 'لحوكمة البيانات', 56.16),
    ('s92b.beat1', 'هل قراراتها ملزمة للوزارات', 60.50),
    ('s91.no_law', 'لحماية البيانات الشخصية', 64.37),
    ('s92.no_regulator', 'جهة رقابة مختصة', 68.72),
    ('s92.no_date', 'ولا تاريخ', 70.36),
    ('s89.who_sees', 'فمنو يطلع على البيانات', 71.91),
    ('s89.leaked', 'إذا تسربت', 74.61),
]


class Chapter11(ChapterDriver):
    chapter_id = "ch11"
    asr_file = "cues-ch11_14-asr.json"
    word_cues = CH11_WORD_CUES
    CAMERA_FOCUS_PUSHES = {
        "S84AiNeedsGround": focus(22.0, -14.0, 1.08, 0.70),
        "S85WhoIsResponsible": focus(20.0, 12.0, 1.08, 0.70),
        "S86SameSlogan": focus(16.0, -10.0, 1.06, 0.60),
        "S87SensitiveTransfer": focus(18.0, -10.0, 1.07, 0.65),
        "S90OneRoofOneApp": focus(20.0, -14.0, 1.08, 0.70),
        "S92bDataGovernance": focus(18.0, 10.0, 1.07, 0.65),
        "S91AppWithoutLaw": focus(20.0, -12.0, 1.08, 0.70),
        "S89WhoSeesData": focus(20.0, 12.0, 1.08, 0.70),
    }
    SHOTS = (
        _s10.S84AiNeedsGround, _s10.S85WhoIsResponsible, _s10.S86SameSlogan,
        _s11.S87SensitiveTransfer, _s11.S90OneRoofOneApp, _s11.S88FearNotTransfer,
        _s11.S92bDataGovernance, _s11.S91AppWithoutLaw, _s11.S92NoDate, _s11.S89WhoSeesData,
    )

    RETENTION_BEATS = (
        ("s90.unified_app", "ch11.rehook_unified_app", "tension_rise_ch11"),
        ("s91.no_law", "ch11.rehook_no_privacy_law", "sub_drop_ch11"),
        ("s89.who_sees", "ch11.rehook_who_sees_data", "accountability_rehook_ch11"),
    )

    def cue_chapter_sfx(self):
        self.cue_sound("transition", label="ch11.s84_ai_ground", at=self.cue_at("s84.ai_ground", 1.54))
        self.cue_sound("riser", gain_db=-21.5, label="ch11.riser_digital_sovereignty", at=self.riser_at("s86.sovereignty", 29.67))
        self.cue_sound("stinger", label="ch11.s86_digital_sovereignty", at=self.cue_at("s86.sovereignty", 29.67))
        self.cue_sound("hero_pop", label="ch11.s87_sensitive_data", at=self.cue_at("s87.sensitive", 39.53))
        self.cue_sound("tension_riser", gain_db=-21.0, label="ch11.rehook_unified_app", at=self.riser_at("s90.unified_app", 43.49))
        self.cue_sound("hero_pop", label="ch11.s90_unified_app", at=self.cue_at("s90.unified_app", 43.49))
        self.cue_sound("transition", label="ch11.s92b_data_governance", at=self.cue_at("s92b.framework", 56.16))
        self.cue_sound("sub_drop", gain_db=-20.5, label="ch11.rehook_no_privacy_law", at=self.cue_at("s91.no_law", 64.37))
        self.cue_sound("alert", label="ch11.s91_no_protection_law", at=self.cue_at("s91.no_law", 64.37))
        self.cue_sound("tension_swell", gain_db=-21.0, label="ch11.rehook_who_sees_data", at=self.riser_at("s89.who_sees", 71.91))
        self.cue_sound("stinger", label="ch11.s89_leak_accountability", at=self.cue_at("s89.leaked", 74.61))

    def construct(self):
        self.run_standard_chapter()
        self.camera_focus_push(**self.outro_focus_kwargs())


CH12_WORD_CUES = [
    ('s93.lead1', 'حجة المؤيدين', 0.41),
    ('s93.lead2', 'رأي خبير', 3.68),
    ('s93.necessity', 'ضرورة وطنية', 9.91),
    ('s93b.ahmed_kazem', 'وأحمد كاظم', 15.43),
    ('s93b.condition', 'صلاحيات واضحة', 20.85),
    ('s93b.beat1', 'النقل جانت', 25.45),
    ('s93b.beat2', 'ألفين وخمسة', 30.46),
    ('s94.no_budget', 'ميزانية مستقلة', 35.06),
    ('s95.no_minister', 'بلا وزير', 36.69),
    ('s96.dedicated', 'وزارة مخصصة', 39.25),
    ('s97.sig_law', 'قانون التوقيع الإلكتروني', 42.93),
    ('s97.thirteen_years', 'تلطعش سنة', 46.30),
    ('s98.instructions', 'تعليمات رقم واحد', 50.08),
    ('s98.beat1', 'وصدرت عن', 54.68),
    ('s99.market', 'بالسوق', 59.28),
    ('s100.competitor', 'نافس الوزير', 65.11),
    ('s101.draft', 'مشروع قانون الاقتصاد الرقمي', 69.30),
    ('s101.tail1', 'صلاحيات', 74.61),
]


class Chapter12(ChapterDriver):
    chapter_id = "ch12"
    asr_file = "cues-ch11_14-asr.json"
    word_cues = CH12_WORD_CUES
    CAMERA_FOCUS_PUSHES = {
        "S93bAhmedKazem": focus(18.0, -12.0, 1.07, 0.65),
        "S96DedicatedMinistry": focus(18.0, 10.0, 1.07, 0.65),
        "S97SignatureLaw2012": focus(20.0, 12.0, 1.08, 0.70),
        "S99MarketActivation": focus(18.0, -12.0, 1.07, 0.65),
        "S100CompetitorNotUnifier": focus(22.0, -14.0, 1.09, 0.70),
        "S101PowersUnsettled": focus(18.0, -10.0, 1.07, 0.65),
    }
    SHOTS = (
        _s12.S93ScatteredFields, _s12.S93bAhmedKazem, _s12.S94NoMinisterNoBudget,
        _s12.S95MinisterSolved, _s12.S96DedicatedMinistry, _s12.S97SignatureLaw2012,
        _s12.S98Instructions2025, _s12.S99MarketActivation,
        _s12.S100CompetitorNotUnifier, _s12.S101PowersUnsettled,
    )

    RETENTION_BEATS = (
        ("s93b.condition", "ch12.rehook_clear_powers", "condition_rehook_ch12"),
        ("s97.thirteen_years", "ch12.rehook_thirteen_years", "tension_rise_ch12"),
        ("s100.competitor", "ch12.rehook_competitor_risk", "sub_drop_ch12"),
    )

    def cue_chapter_sfx(self):
        self.cue_sound("hero_pop", label="ch12.s93_national_necessity", at=self.cue_at("s93.necessity", 9.91))
        self.cue_sound("tension_swell", gain_db=-21.0, label="ch12.rehook_clear_powers", at=self.riser_at("s93b.condition", 20.85))
        self.cue_sound("riser", gain_db=-21.5, label="ch12.rehook_thirteen_years", at=self.riser_at("s97.thirteen_years", 46.30))
        self.cue_sound("counter_tick", label="ch12.s97_thirteen_years", at=self.cue_at("s97.thirteen_years", 46.30))
        self.cue_sound("transition", label="ch12.s98_instructions_2025", at=self.cue_at("s98.instructions", 50.08))
        self.cue_sound("hero_pop", label="ch12.s99_market_activation", at=self.cue_at("s99.market", 59.28))
        self.cue_sound("sub_drop", gain_db=-20.5, label="ch12.rehook_competitor_risk", at=self.cue_at("s100.competitor", 65.11))
        self.cue_sound("alert", label="ch12.s100_competitor_risk", at=self.cue_at("s100.competitor", 65.11))
        self.cue_sound("stinger", label="ch12.s101_unsettled_draft", at=self.cue_at("s101.draft", 69.30))

    def construct(self):
        self.run_standard_chapter()
        self.camera_focus_push(**self.outro_focus_kwargs(theta_deg=8.0))


CH13_WORD_CUES = [
    ('s102.gtmi', 'قبل', 0.00),
    ('s102.beat1', 'متوسط بسيط', 4.49),
    ('s102.beat2', 'العراق بمؤشر', 9.37),
    ('s102.score', 'ستة وأربعين', 13.86),
    ('s102.beat3', 'منها', 15.45),
    ('s102.beat4', 'منشورة عن', 21.24),
    ('s102b.core', 'بالأنظمة الأساسية', 26.92),
    ('s103.services', 'وبتقديم الخدمات', 29.01),
    ('s105.engagement', 'بمشاركة المواطنين', 31.91),
    ('s104.enablers', 'وبالممكنات', 36.79),
    ('s107.gap', 'الفجوة حوكمة', 44.57),
    ('s107.beat1', 'تسعة وتسعين', 50.65),
    ('s106.rounded', 'أرقام المحاور مقرّبة', 56.33),
    ('s106.beat1', 'وتسعين اقتصاداً', 60.81),
    ('s108.saudi', 'والمجموعة', 65.30),
    ('s108.jordan', 'والأردن', 66.60),
    ('s108.beat1', 'وبقت سياسات', 71.88),
    ('s109.jordan_model', 'وياها', 76.77),
    ('s109.beat1', 'مو نسخة', 82.05),
    ('s109.lesson', 'جهة وحدة تقود', 87.33),
    ('s110.benchmark', 'المعيار', 91.82),
    ('s110.tail1', 'وحده', 96.30),
    ('s110.tail2', 'وقانون ما', 100.39),
]


class Chapter13(ChapterDriver):
    chapter_id = "ch13"
    asr_file = "cues-ch11_14-asr.json"
    word_cues = CH13_WORD_CUES
    CAMERA_FOCUS_PUSHES = {
        "S102GtmiRecall": focus(18.0, -12.0, 1.07, 0.65),
        "S107RealProblem": focus(16.0, 10.0, 1.06, 0.65),
        "S106CoreAndTotal": focus(20.0, 12.0, 1.08, 0.70),
        "S108SaudiJordan": focus(22.0, -16.0, 1.09, 0.75),
        "S109JordanOneEntity": focus(18.0, -12.0, 1.07, 0.65),
        "S110Benchmark": focus(16.0, 10.0, 1.06, 0.65),
    }
    SHOTS = (
        _s13.S102GtmiRecall, _s13.S102bCore60, _s13.S103Services64, _s13.S105Engagement25,
        _s13.S104Enablers36, _s13.S107RealProblem, _s13.S106CoreAndTotal,
        _s13.S108SaudiJordan, _s13.S109JordanOneEntity, _s13.S110Benchmark,
    )

    RETENTION_BEATS = (
        ("s102.score", "ch13.rehook_gtmi_score", "benchmark_rehook_ch13"),
        ("s107.gap", "ch13.rehook_governance_gap", "sub_drop_ch13"),
        ("s109.lesson", "ch13.rehook_single_entity", "tension_rise_ch13"),
    )

    def cue_chapter_sfx(self):
        self.cue_sound("tension_swell", gain_db=-21.5, label="ch13.rehook_gtmi_score", at=self.riser_at("s102.score", 13.86))
        self.cue_sound("counter_tick", label="ch13.s102_gtmi_46_4", at=self.cue_at("s102.score", 13.86))
        self.cue_sound("sub_drop", gain_db=-20.5, label="ch13.rehook_governance_gap", at=self.cue_at("s107.gap", 44.57))
        self.cue_sound("alert", label="ch13.s107_governance_gap", at=self.cue_at("s107.gap", 44.57))
        self.cue_sound("counter_tick", label="ch13.s106_core_total_3d", at=self.cue_at("s106.rounded", 56.33))
        self.cue_sound("hero_pop", label="ch13.s108_saudi_jordan", at=self.cue_at("s108.saudi", 65.30))
        self.cue_sound("tension_riser", gain_db=-21.0, label="ch13.rehook_single_entity", at=self.riser_at("s109.lesson", 87.33))
        self.cue_sound("transition", label="ch13.s109_single_entity", at=self.cue_at("s109.lesson", 87.33))
        self.cue_sound("stinger", label="ch13.s110_benchmark", at=self.cue_at("s110.benchmark", 91.82))

    def construct(self):
        self.run_standard_chapter()
        self.camera_focus_push(**self.outro_focus_kwargs())


CH14_WORD_CUES = [
    ('s111.three_tests', 'بالاختبارات الثلاثة', 0.77),
    ('s111.docs', 'بالوثائق المنشورة', 3.55),
    ('s118.account', 'أولاً، الحساب', 10.67),
    ('s118.million_150', 'للمية وخمسين مليون دولار', 16.51),
    ('s118.audit', 'كشفاً مالياً مدققاً', 19.29),
    ('s118.beat1', 'دورة مالية سنوية كاملة', 24.00),
    ('s113.three_months', 'وعد الثلاثة أشهر', 28.68),
    ('s113.published_docs', 'ومسودة قانون الوزارة', 30.31),
    ('s112.feasibility', 'ودراسة الجدوى المنشورة', 35.38),
    ('s115.draft_law', 'يحسم الصلاحيات', 39.31),
    ('s116.protect', 'ويحمي البيانات والباحثين', 42.86),
    ('s116.beat1', 'وإذا انكتبت وما انشرت', 47.00),
    ('s117.transparency', 'الشفافية ما تحققت', 51.10),
    ('s114.hundred_days', 'خطة مية يوم', 57.32),
    ('s114.committee', 'بمقدمة التشريعات اللازمة', 62.40),
    ('s117b.start_end', 'بدايتها ونهايتها', 64.41),
    ('s119.transaction', 'وثالثاً، المعاملة', 67.58),
    ('s120.comments', 'بالتعليقات', 70.36),
    ('s120.mobile', 'من الموبايل بلا ورق', 72.37),
    ('s122.verdict', 'الحكم بالنتائج', 77.07),
    ('s122.no_law', 'ولا كلفة معلنة', 82.53),
    ('s123.year_2015', 'بدمج ألفين وخمسطعش', 87.99),
    ('s123.risk', 'الخطر اليوم نفسه', 91.53),
    ('s121.return', 'وبالمتابعة', 94.59),
    ('s121.budget', 'والموازنة بنصها الرسمي', 95.46),
    ('s121.settlement', 'الدفع عليك', 100.15),
    ('s121.beat1', 'ثبتت تشكيلات ومناصب', 105.00),
    ('s121b.who_pays', 'منو يدفع', 111.45),
    ('s121b.who_benefits', 'منو يستفيد', 112.70),
    ('s121b.equation', 'تنقلب المعادلة', 117.02),
    ('s124.end_bridge', 'وبالفيديو الجاي', 120.94),
    ('s124.followup', 'كدامكم خطوة بخطوة', 126.02),
    ('s124.out', 'يرجّعك للورق', 130.23),
]


class Chapter14(ChapterDriver):
    chapter_id = "ch14"
    asr_file = "cues-ch11_14-asr.json"
    word_cues = CH14_WORD_CUES
    CAMERA_FOCUS_PUSHES = {
        "S111ThreeTests": focus(18.0, -12.0, 1.07, 0.65),
        "S113DraftDeadline": focus(16.0, 10.0, 1.06, 0.65),
        "S114HundredDayPlan": focus(18.0, -10.0, 1.07, 0.65),
        "S119RealTransaction": focus(20.0, 12.0, 1.08, 0.70),
        "S122Verdict": focus(20.0, -12.0, 1.08, 0.70),
        "S123Year2015": focus(18.0, 10.0, 1.07, 0.65),
        "S121bWhoPaysWhoBenefits": focus(16.0, -10.0, 1.07, 0.65),
    }
    SHOTS = (
        _s14.S111ThreeTests, _s14.S118TransparentAccount,
        _s14.S113DraftDeadline, _s14.S112FeasibilityStudy,
        _s14.S115DraftMustSettle, _s14.S116DataAndResearchers,
        _s14.S117PrepareNotPublish, _s14.S114HundredDayPlan,
        _s14.S117bHundredDayRequirements, _s14.S119RealTransaction,
        _s14.S120CommentsQuestion, _s14.S122Verdict, _s14.S123Year2015,
        _s14.S121DocumentedFollowUp, _s14.S121bWhoPaysWhoBenefits,
        _s14.S124EndBridge,
    )

    RETENTION_BEATS = (
        ("s111.three_tests", "ch14.rehook_three_tests", "climax_rehook_ch14"),
        ("s117.transparency", "ch14.rehook_transparency_gap", "tension_rise_ch14"),
        ("s122.verdict", "ch14.rehook_results_verdict", "sub_drop_ch14"),
        ("s121b.who_pays", "ch14.rehook_who_pays_payoff", "closing_payoff_ch14"),
    )

    def cue_chapter_sfx(self):
        self.cue_sound("riser", gain_db=-21.5, label="ch14.rehook_three_tests", at=self.riser_at("s111.three_tests", 0.77))
        self.cue_sound("hero_pop", label="ch14.s111_three_tests", at=self.cue_at("s111.three_tests", 0.77))
        self.cue_sound("tension_riser", gain_db=-21.0, label="ch14.rehook_transparency_gap", at=self.riser_at("s117.transparency", 51.10))
        self.cue_sound("alert", label="ch14.s117_transparency_gap", at=self.cue_at("s117.transparency", 51.10))
        self.cue_sound("counter_tick", label="ch14.s114_hundred_days", at=self.cue_at("s114.hundred_days", 57.32))
        self.cue_sound("sub_drop", gain_db=-20.5, label="ch14.rehook_results_verdict", at=self.cue_at("s122.verdict", 77.07))
        self.cue_sound("stinger", label="ch14.s122_results_verdict", at=self.cue_at("s122.verdict", 77.07))
        self.cue_sound("counter_tick", label="ch14.s123_year_2015_warning", at=self.cue_at("s123.year_2015", 87.99))
        self.cue_sound("tension_swell", gain_db=-21.0, label="ch14.rehook_who_pays_payoff", at=self.riser_at("s121b.who_pays", 111.45))
        self.cue_sound("hero_pop", label="ch14.s121b_who_pays_payoff", at=self.cue_at("s121b.who_pays", 111.45))

    def construct(self):
        self.run_standard_chapter()
        self.camera_focus_push(
            **self.outro_focus_kwargs(
                zoom=1.04,
                phi_deg=8.0,
                theta_deg=0.0,
                run_time=0.55,
                label="ch14.closing_settle",
            )
        )


CHAPTER_DRIVERS: tuple[type[ChapterDriver], ...] = (
    Chapter01,
    Chapter02,
    Chapter03,
    Chapter04,
    Chapter05,
    Chapter06,
    Chapter07,
    Chapter08,
    Chapter09,
    Chapter10,
    Chapter11,
    Chapter12,
    Chapter13,
    Chapter14,
)

CHAPTER_BY_NUM: dict[int, type[ChapterDriver]] = {
    1: Chapter01,
    2: Chapter02,
    3: Chapter03,
    4: Chapter04,
    5: Chapter05,
    6: Chapter06,
    7: Chapter07,
    8: Chapter08,
    9: Chapter09,
    10: Chapter10,
    11: Chapter11,
    12: Chapter12,
    13: Chapter13,
    14: Chapter14,
}

__all__ = [
    "CHAPTER_BY_NUM",
    "CHAPTER_DRIVERS",
    "ChapterDriver",
    "focus",
    "Chapter01",
    "Chapter02",
    "Chapter03",
    "Chapter04",
    "Chapter05",
    "Chapter06",
    "Chapter07",
    "Chapter08",
    "Chapter09",
    "Chapter10",
    "Chapter11",
    "Chapter12",
    "Chapter13",
    "Chapter14",
]
