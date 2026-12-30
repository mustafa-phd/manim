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
    extra_cues: tuple[str, ...] = (),
) -> dict[str, float | bool | tuple[str, ...]]:
    """Build a declarative `CAMERA_FOCUS_PUSHES` beat specification."""
    spec: dict[str, float | bool | tuple[str, ...]] = {
        "phi_deg": float(phi_deg),
        "theta_deg": float(theta_deg),
        "zoom": float(zoom),
        "run_time": float(run_time),
        "restore": bool(restore),
    }
    if extra_cues:
        spec["extra_cues"] = tuple(extra_cues)
    return spec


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
    ('s01.iraq_pass', 'بوعود عراق باس', 4.70),
    ('s01.cloud', 'الحوسبة السحابية', 5.83),
    ('s01.google_cloud', 'كوكل كلاود', 7.44),
    ('s01.loop', 'تخلصك من', 8.20),
    ('s01.out', 'الورق', 8.96),
    ('s03.plate', 'لو رسوم يدعمها', 9.72),
    ('s03.q', 'ترفع كلفة التوصيل', 11.69),
    ('s03.lab', 'مناصب ومخصصات جديدة', 13.95),
    ('s03.out', 'هيام الياسري', 16.69),
    ('s05.plate', 'مقياس نضج الحكومة الرقمية', 20.94),
    ('s05.iraq.name', 'العراق', 22.45),
    ('s05.iraq.value', 'أقل من النصف', 23.21),
    ('s05.out', 'من مية', 24.71),
    ('s06.plate', 'انولدت الكتابة', 25.94),
    ('s06.clay', 'ألواح الطين', 27.07),
    ('s06.identity', 'وينحجى عن هوية', 30.19),
    ('s06.now', 'الدولة الرقمية', 33.58),
    ('s06.tag', 'بلا مصدر رسمي منشور', 34.43),
    ('s06.out', 'منو يستفيد', 38.58),
    ('s04.plate', 'الوزير محمد الدراجي', 39.43),
    ('s04.hero', 'الثانية بعد النفط', 45.19),
    ('s04.unit', 'بالمدخلات المالية', 46.32),
    ('s04.out', 'وبأي سنة', 50.57),
    ('s02.plate', 'الوزارة قائمة', 51.33),
    ('s02.doc', 'بقرار نيابي وقرار مجلس وزراء', 53.31),
    ('s02.hero', 'بلا قانون خاص منشور', 55.57),
    ('s02.beat1', 'نختبرها بثلاثة اختبارات', 59.44),
    ('s02.beat2', 'ونمر على أهدافها الأربعة', 65.19),
    ('s02.beat3', 'وقبل الحكم نسمع المؤيدين', 69.06),
    ('s02.out', 'أحمد كاظم', 73.69),
    ('s07.plate', 'البرلمان صوّت عليها', 74.45),
    ('s07.keep', 'الاقتصاد الرقمي والحوكمة', 78.31),
    ('s07.drop1', 'والعلوم', 79.44),
    ('s07.drop2', 'والتكنولوجيا', 80.20),
    ('s07.beat1', 'من الطين إلى النور', 85.67),
    ('s07.beat2', 'بلا مصدر رسمي منشور', 89.92),
    ('s07.q', 'والاسم مو زينة', 95.30),
    ('s07.out', 'صلاحياتها وكلفتها', 99.55),
    ('s08.plate', 'هاي الأهداف', 100.31),
    ('s08.beat1', 'وتوطين البيانات بسحابة وطنية', 106.16),
    ('s08.citizen', 'حماية بيانات المواطن', 111.53),
    ('s08.path', 'مو هدف رابع', 115.40),
    ('s08.door', 'توطين البيانات', 118.42),
    ('s08.out', 'والحوكمة', 119.18),
]


class Chapter01(ChapterDriver):
    opening_mode = True
    chapter_id = "ch01"
    asr_file = "cues-ch01-asr.json"
    word_cues = CH01_WORD_CUES
    CAMERA_FOCUS_PUSHES = {
        "S05Gtmi": focus(20.0, 12.0, 1.08, 0.70),
        "S04SecondAfterOil": focus(16.0, -10.0, 1.07, 0.65),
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
        self.cue_sound("tension_riser", gain_db=-21.0, label="ch01.tension_opening_loop", at=self.cue_at("s01.loop", 8.90))
        self.cue_sound("stinger", label="ch01.rehook_opening_loop", at=self.cue_at("s01.loop", 8.90))
        self.cue_sound("counter_tick", label="ch01.s05_gtmi_score", at=self.cue_at("s05.iraq.value", 23.20))
        self.cue_sound("hero_pop", label="ch01.s04_money_at_stake", at=self.cue_at("s04.hero", 45.20))
        self.cue_sound("sub_drop", gain_db=-20.5, label="ch01.sub_drop_no_law_590", at=self.cue_at("s02.hero", 55.60))
        self.cue_sound("alert", label="ch01.s02_no_law_590", at=self.cue_at("s02.hero", 55.60))
        self.cue_sound("tension_swell", gain_db=-21.0, label="ch01.tension_name_shrink", at=self.cue_at("s07.drop1", 79.40))
        self.cue_sound("stinger", label="ch01.s07_name_shrink", at=self.cue_at("s07.drop1", 79.40))
        self.cue_sound("transition", label="ch01.s08_four_goals_exit", at=self.cue_at("s08.door", 118.20))

    def construct(self):
        self.run_standard_chapter()
        self.camera_focus_push(**self.outro_focus_kwargs(zoom=1.05, phi_deg=12.0, theta_deg=-8.0))


CH02_WORD_CUES = [
    ('S09:هدف', 'هسه نختبرها هدف', 1.13),
    ('S09:الاستعداد', 'الاستعداد', 6.13),
    ('S09:لإطلاقه', 'لإطلاقه', 6.89),
    ('S09:خدمات', 'قائمة خدمات', 10.00),
    ('S10:وقبله', 'وقبله', 10.76),
    ('S10:بوابة', 'بوابة أور', 11.52),
    ('S12:نيسان', 'بنيسان', 15.38),
    ('S12:ألف', 'لألف', 17.64),
    ('S12:خدماتها', 'وثمانية وأربعين', 18.40),
    ('S12:اليوم', 'مو عدد اليوم', 23.50),
    ('S11:ورقية', 'وخدمة ورقية', 24.63),
    ('S11:إلكترونية', 'بوابة إلكترونية', 26.14),
    ('S11:beat1', 'والمركز الوطني', 30.38),
    ('S11:beat2', 'حسب التعليمات', 35.86),
    ('S11:نقل', 'داخل هالنقل صراحة', 38.88),
    ('S14:فالاختبار', 'فالاختبار', 41.99),
    ('S14:عراق', 'عراق باس', 42.75),
    ('S14:يوحّد', 'يوحّد أور', 43.51),
    ('S14:لو', 'لو', 44.27),
    ('S14:يكررها', 'يكررها', 45.03),
    ('S13:الاسم', 'الاسم', 45.79),
    ('S13:نفسه', 'نفسه', 46.55),
    ('S13:انستعمل', 'انستعمل', 47.31),
    ('S13:كورونا', 'لفحوص كورونا', 48.07),
    ('S13:شهاداتها', 'وشهاداتها', 48.83),
    ('rehook.ch02_zero_cash', 'بس السؤال الأهم بعده جاي', 51.24),
    ('S13:beat1', 'وأغلب الفلوس', 57.00),
    ('S15:الهدف', 'الهدف الثاني', 62.85),
    ('S15:صفر', 'صفر', 63.61),
    ('S15:نقد', 'نقد', 64.37),
    ('S15:بالحرف', 'إصدار العملة', 65.49),
    ('S15:تقليل', 'بيد البنك المركزي', 66.25),
    ('S16:تقني', 'تقني', 68.61),
    ('S16:الدينار', 'الدينار', 73.99),
    ('S16:الإلكتروني', 'الإلكتروني', 74.75),
    ('S16:البنك', 'الأداة النقدية', 77.48),
    ('S16:المركزي', 'مو بيد الوزارة', 78.24),
    ('S17:أيلول', 'أيلول', 80.12),
    ('S17:حوالي', 'حوالي', 82.86),
    ('S17:أربعة', 'أربعة', 83.62),
    ('S17:وتسعين', 'وتسعين', 84.38),
    ('S17:العملة', 'العملة', 85.14),
    ('S17:المصدرة', 'المصدرة', 85.90),
    ('S17:التداول', 'التداول', 88.23),
    ('S17:tail1', 'تقليل جبير للتعامل', 92.48),
    ('S17:مصارف', 'الثقة بالمصارف', 96.35),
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
        _s02.S14UnifyOrRepeat, _s02.S13SameName, _s02.S15ZeroCash, _s02.S16DigitalDinar,
        _s02.S17Cash94,
    )
    RETENTION_BEATS = (
        ("rehook.ch02_zero_cash", "ch02.rehook_zero_cash", "rehook_2m30_3m00"),
    )

    def cue_chapter_sfx(self):
        self.cue_sound("hero_pop", label="ch02.s09_iraq_pass", at=self.cue_at("S09:الاستعداد", 5.34))
        self.cue_sound("counter_tick", label="ch02.s12_total_1048", at=self.cue_at("S12:ألف", 16.47))
        self.cue_sound("alert", label="ch02.s14_unify_or_repeat", at=self.cue_at("S14:يوحّد", 41.95))
        self.cue_sound("tension_riser", gain_db=-21.0, label="ch02.riser_zero_cash", at=self.cue_at("rehook.ch02_zero_cash", 50.06))
        self.cue_sound("stinger", label="ch02.rehook_zero_cash", at=self.cue_at("rehook.ch02_zero_cash", 50.06))
        self.cue_sound("stinger", label="ch02.s15_zero_cash", at=self.cue_at("S15:صفر", 61.21))
        self.cue_sound("sub_drop", gain_db=-20.5, label="ch02.sub_drop_cash_94", at=self.cue_at("S17:وتسعين", 80.70))
        self.cue_sound("counter_tick", label="ch02.s17_cash_94", at=self.cue_at("S17:وتسعين", 80.70))

    def construct(self):
        self.run_standard_chapter()
        self.camera_focus_push(**self.outro_focus_kwargs())


CH03_WORD_CUES = [
    ('S18:توطين', 'توطين', 0.75),
    ('S18:البيانات', 'البيانات', 1.51),
    ('S18:سحابة', 'السحابة الوطنية', 6.13),
    ('S18:داخل', 'داخل', 8.02),
    ('S18:البلد', 'البلد', 8.78),
    ('S18:حماية', 'إرم بزنس', 10.38),
    ('S19:انفتح', 'المركز الوطني للتحول الرقمي', 11.51),
    ('S19:وعشرين', 'يوفرها للدوائر', 13.87),
    ('S19:مذكرة', 'وبثلاثة عشر كانون الأول', 14.63),
    ('S19:وطنية', 'اجتمع الوزير', 17.27),
    ('rehook.ch03_google_reality', 'ويا مدير كوكل', 18.12),
    ('S19b:اجتمع', 'الإقليمي', 19.25),
    ('S19b:كوكل', 'ويا Commercis', 20.01),
    ('S19b:Commercis', 'Commercis', 21.14),
    ('S19b:مذكرة', 'مذكرة تفاهم', 25.76),
    ('S19b:beat1', 'والطلب وحده', 30.38),
    ('S19b:وقّعت', 'وقّعت', 34.63),
    ('S19b:beat2', 'ومركز بيانات', 38.88),
    ('S19b:استعداد', 'استعدادها', 42.75),
    ('S19b:مشتغل', 'مشتغل', 45.86),
    ('S19b:ملزماً', 'ملزماً', 48.13),
    ('S20:تكملون', 'تكملون', 49.36),
    ('S20:الموجود', 'الموجود', 50.12),
    ('S20:خط ثاني بصفّه؟', 'خط ثاني بصفّه؟', 50.88),
    ('S20:يملك', 'يملك البيانات', 53.13),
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
        self.cue_sound("hero_pop", label="ch03.s18_data_localization", at=self.cue_at("S18:توطين", 0.81))
        self.cue_sound("transition", label="ch03.s19_national_cloud", at=self.cue_at("S19:مذكرة", 14.66))
        self.cue_sound("tension_riser", gain_db=-21.0, label="ch03.riser_google_reality", at=self.cue_at("rehook.ch03_google_reality", 18.25))
        self.cue_sound("stinger", label="ch03.rehook_google_reality", at=self.cue_at("rehook.ch03_google_reality", 18.25))
        self.cue_sound("tension_swell", gain_db=-21.0, label="ch03.tension_nonbinding_mou", at=self.cue_at("S19b:ملزماً", 49.21))
        self.cue_sound("sub_drop", gain_db=-20.5, label="ch03.sub_drop_nonbinding_mou", at=self.cue_at("S19b:ملزماً", 49.21))
        self.cue_sound("alert", label="ch03.s19b_nonbinding_mou", at=self.cue_at("S19b:ملزماً", 49.21))
        self.cue_sound("riser", gain_db=-21.5, label="ch03.riser_ownership_question", at=self.cue_at("S20:يملك", 54.06))
        self.cue_sound("stinger", label="ch03.s20_ownership_question", at=self.cue_at("S20:يملك", 54.06))

    def construct(self):
        self.run_standard_chapter()
        self.camera_focus_push(**self.outro_focus_kwargs(theta_deg=8.0))


CH04_WORD_CUES = [
    ('S21:lead1', 'الهدف الرابع', 0.38),
    ('S21:تقارير', 'نقلت تقارير', 5.03),
    ('S21:lead2', 'تشرين الأول', 6.92),
    ('S21:أربعة', 'أربعة', 10.41),
    ('S21:خمسة', 'خمسة', 15.41),
    ('S21:beat1', 'الرقم بوكالة', 20.03),
    ('S21:وستمية', 'وستمية', 24.66),
    ('S21b:الأرجح', 'الأرجح', 27.40),
    ('S21b:بالدينار', 'بالدينار', 31.64),
    ('S21b:ألف', 'ألف', 34.01),
    ('S21b:يساوي', 'يساوي', 35.14),
    ('S21b:ثلاثة', 'ثلاثة', 38.63),
    ('S21b:beat1', 'بعدين خمسة', 43.25),
    ('S21b:beat2', 'الأول بلا', 47.88),
    ('S21b:beat3', 'ثبّتوا العملة', 53.63),
    ('S22:عملياتها', 'عملياتها', 59.39),
    ('S22:مراكز', 'مراكز', 60.62),
    ('S22:خارج', 'خارج', 61.75),
    ('S22:البلاد', 'البلاد', 62.51),
    ('S22:التحصيل', 'التحصيل', 63.64),
    ('S24:إعلانات', 'إعلانات', 66.37),
    ('S24:ميديا', 'ميديا', 67.13),
    ('S24:beat1', 'توك ويوتيوب', 72.88),
    ('S24:بلا', 'بلا', 78.36),
    ('S24:مكاتب', 'مكاتب', 79.12),
    ('S24:تستحصل', 'الدولة ما جانت تستحصل', 81.48),
    ('S24:لبرّا', 'لبرّا', 84.87),
    ('rehook.ch04_math_twist', 'ولحد التسجيل ما ظهر تعريف', 85.72),
    ('S24:beat2', 'لو نشاط', 90.35),
    ('S24:beat2c', 'وهنا تنفتح المفاجأة', 95.73),
    ('S24:beat3', 'رقم معلن', 100.73),
    ('S24:beat4', 'وبعدها نشوف', 106.11),
    ('S24:beat5', 'نختبر أضيق', 111.11),
    ('S28:خمسة', 'خمسة', 116.11),
    ('S28:مو', 'مو', 117.99),
    ('S28:أرباح', 'أرباح', 118.75),
    ('S28:صافي', 'وحدة', 119.98),
    ('S29:خمسة', 'بإيرادات', 121.11),
    ('S29:هامش', 'هامش', 122.62),
    ('S29:ضريبة', 'قاعدة', 126.86),
    ('S29:الناتج', 'الناتج', 130.73),
    ('S29:مليون', 'مليون', 131.87),
    ('S29:عشرين', 'عشرين', 133.10),
    ('S29:مبيعات', 'لو كل المبيعات ربح', 135.74),
    ('S29b:المستحيل', 'المستحيل', 139.23),
    ('S29b:ثمانمية', 'ثمانمية', 139.99),
    ('S29b:beat1', 'مو توقع', 144.61),
    ('S29b:beat2', 'على نسبة', 149.23),
    ('S29b:أقل', 'أقل', 153.85),
    ('S29b:ينتقل', 'فشكد منها راح ينتقل', 157.72),
]


class Chapter04(ChapterDriver):
    chapter_id = "ch04"
    asr_file = "cues-ch02_04-asr.json"
    word_cues = CH04_WORD_CUES
    CAMERA_FOCUS_PUSHES = {
        "S21TradeJump": focus(16.0, 10.0, 1.06, 0.65),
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
        self.cue_sound("counter_tick", label="ch04.s21_trade_jump", at=self.cue_at("S21:وستمية", 24.81))
        self.cue_sound("hero_pop", label="ch04.s21b_dinar_conversion", at=self.cue_at("S21b:يساوي", 35.58))
        self.cue_sound("alert", label="ch04.s22_outside_tax", at=self.cue_at("S22:التحصيل", 64.13))
        self.cue_sound("tension_riser", gain_db=-21.0, label="ch04.riser_math_twist", at=self.cue_at("rehook.ch04_math_twist", 85.42))
        self.cue_sound("stinger", label="ch04.rehook_math_twist", at=self.cue_at("rehook.ch04_math_twist", 85.42))
        self.cue_sound("counter_tick", label="ch04.s29_tax_math", at=self.cue_at("S29:الناتج", 128.32))
        self.cue_sound("sub_drop", gain_db=-20.5, label="ch04.sub_drop_impossible_840", at=self.cue_at("S29b:المستحيل", 136.41))
        self.cue_sound("stinger", label="ch04.s29b_impossible_840", at=self.cue_at("S29b:المستحيل", 136.41))

    def construct(self):
        self.run_standard_chapter()
        self.camera_focus_push(**self.outro_focus_kwargs())


CH05_WORD_CUES = [
    ('s32.ring', 'قارنوا', 0.00),
    ('s32.arc', 'غطى', 1.89),
    ('s32.centre', 'ثمانية', 2.65),
    ('s32.drop', 'الإيرادات', 4.15),
    ('s32.other_arc', 'وغير', 6.13),
    ('s32.leader', 'النفطية', 6.89),
    ('s32.other', 'خمسطعش', 7.65),
    ('s31.sheet', 'وبسعر', 8.41),
    ('s31.label', 'للمصارف', 9.25),
    ('s31.hero', 'ألف', 10.38),
    ('s31.unit', 'للدولار', 11.89),
    ('s33.year', 'غير', 12.65),
    ('s33.hero', 'أحدعش', 13.41),
    ('s33.approx', 'مليار', 14.17),
    ('s33.customs', 'المستحيل', 16.51),
    ('s33.beat1', 'النفط', 21.89),
    ('s33b.day', 'ميتين', 25.38),
    ('s33b.tax', 'فالأربعة', 27.64),
    ('s33b.beat1', 'أقل من', 28.88),
    ('s33b.half', 'نص', 29.64),
    ('s33b.one_pct', 'من واحد بالمية من', 32.27),
    ('rehook.ch05_customs_reality', 'واحد ونص بالمية', 35.76),
    ('s34.cables', 'والكمارك', 36.89),
    ('s34.box', 'وحدها', 37.65),
    ('s34.hero', 'وتريليونين', 40.39),
    ('s34.approx', 'أكثر', 44.63),
    ('s34.quay_gold', 'فإذا', 46.62),
    ('s34.quay_rest', 'المقصود', 47.38),
    ('s34.beat1', 'يتجاوز الكمارك', 52.37),
    ('s34.beat2', 'مفيد', 57.37),
    ('s34.threshold', 'منافسة النفط', 58.88),
    ('s34.beat3', 'العبء على منو', 63.51),
    ('S23:فرض', 'فرض', 67.75),
    ('S23:دعم', 'هم دعم رسوم محددة', 70.49),
    ('S23:ضرائب', 'ضرائب', 73.89),
    ('S23:رسوم', 'رسوم', 74.65),
    ('S23:قيمة', 'وما عدنا ضريبة قيمة', 77.00),
    ('S23:بقانون', 'بقانون', 80.49),
    ('S25:انفرض', 'انفرض', 84.74),
    ('S25:طلب', 'طلب', 85.87),
    ('S25:تنتقل', 'تنتقل', 86.63),
    ('S25:المواطن', 'المواطن', 88.99),
    ('S25:كلفة', 'إن الكلفة ما', 92.00),
    ('S26:بائع', 'بائع', 95.12),
    ('S26:ياخذ', 'ياخذ', 96.25),
    ('S26:دفع', 'دفع', 97.01),
    ('S26:الاستلام', 'الاستلام', 97.77),
    ('S26:beat1', 'عن الوزير', 102.01),
    ('S26:beat2', 'وبعشرة كانون', 107.01),
    ('S27:مية', 'مية', 111.63),
    ('S27:وخمسين', 'وخمسين', 112.39),
    ('S27:مليون', 'مليون', 113.15),
    ('S27:beat1', 'وحدة', 116.63),
    ('S27:توفير', 'توفير', 120.88),
    ('s35.title', 'نقارن', 124.37),
    ('s35.saving', 'التوفير', 125.88),
    ('s35.tax', 'وضريبة', 129.00),
    ('s35.baseline', 'بعيد', 133.24),
    ('s35.tower', 'كمارك', 134.38),
    ('s35.tower_lab', 'فوك', 135.98),
    ('s35.beat1', 'تنحسب', 140.13),
    ('cta.midroll_subscribe', 'فاشتركوا من هسه حتى توصلكم المقارنة', 144.48),
    ('s36.promise', 'خلصنا', 148.25),
    ('s36.useful', 'ممكن', 149.48),
    ('s36.second', 'للثانية', 151.36),
    ('s36.narrow', 'بالتعريف', 152.49),
    ('s36.which_law', 'فلوس، بأي قانون', 154.48),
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
        self.cue_sound("hero_pop", label="ch05.s32_oil_share_88", at=self.cue_at("s32.centre", 2.81))
        self.cue_sound("counter_tick", label="ch05.s31_exchange_rate", at=self.cue_at("s31.hero", 11.11))
        self.cue_sound("sub_drop", gain_db=-20.5, label="ch05.sub_drop_half_oil_day", at=self.cue_at("s33b.half", 30.25))
        self.cue_sound("alert", label="ch05.s33b_half_oil_day", at=self.cue_at("s33b.half", 30.25))
        self.cue_sound("tension_riser", gain_db=-21.0, label="ch05.riser_customs_reality", at=self.cue_at("rehook.ch05_customs_reality", 35.43))
        self.cue_sound("stinger", label="ch05.rehook_customs_reality", at=self.cue_at("rehook.ch05_customs_reality", 35.43))
        self.cue_sound("tension_swell", gain_db=-21.0, label="ch05.tension_tax_by_law", at=self.cue_at("S23:بقانون", 75.05))
        self.cue_sound("alert", label="ch05.s23_tax_by_law", at=self.cue_at("S23:بقانون", 75.05))
        self.cue_sound("riser", gain_db=-21.5, label="ch05.riser_customs_tower", at=self.cue_at("s35.tower", 128.99))
        self.cue_sound("stinger", label="ch05.s35_customs_tower", at=self.cue_at("s35.tower", 128.99))
        self.cue_sound("hero_pop", label="ch05.cta_midroll_subscribe", at=self.cue_at("cta.midroll_subscribe", 139.47))

    def construct(self):
        self.run_standard_chapter()
        self.camera_focus_push(**self.outro_focus_kwargs())


CH06_WORD_CUES = [
    ('s37.road', 'الاختبار الثاني', 0.38),
    ('s37.decision', 'ومنو يملك القرار والبيانات', 5.00),
    ('s37.apr', 'قرار نيابي', 10.38),
    ('s37.court_date', 'وبثلاثة عشر كانون الأول', 16.13),
    ('s37.sep', 'المحكمة الاتحادية', 19.15),
    ('s37.interest', 'الرد لأن شرط المصلحة', 23.40),
    ('s37.jun', 'للمادة ستة وثمانين', 27.64),
    ('s37.const_law', 'تشكيل الوزارات ووظائفها', 30.38),
    ('s37.procedural', 'الرد إجرائي، وما حسم', 33.40),
    ('s37.revenue_q', 'ومنو يجمع الإيراد', 37.27),
    ('s37.oct', 'خلال ثلاثة أشهر', 42.27),
    ('s37.no_start', 'فما نحسب شكد مر', 46.52),
    ('s38.invention', 'بداية ثابتة، الحساب اختراع', 49.16),
    ('s38.beat0', 'مو موعد قانوني ملزم', 53.03),
    ('s38.adviser', 'قصة الدراسة', 55.39),
    ('s38.beat1', 'دراسة معمقة أخذت', 60.39),
    ('s38.months', 'وحددها بسبعطعش لثمنطعش شهر', 63.41),
    ('s38.idea', 'الفكرة بدت', 66.90),
    ('s38.over_year', 'كال الدراسة أخذت أكثر', 70.02),
    ('s38.overlap', 'ثلاث مراحل ممكنة', 73.51),
    ('s38.badge', 'ما انشرحت لليوم', 76.52),
    ('s39.feasibility', 'دراسة الجدوى بحزيران', 78.13),
    ('s39.beat1', 'وأوصت بجهة متخصصة', 82.76),
    ('s39.prev_govt', 'السابقة، قبل حكومة علي', 86.15),
    ('s39.hero', 'مية وتلاثة وتلاثين صفحة', 90.02),
    ('s39.reported', 'بلا وثيقة منشورة', 91.63),
    ('s39.two', 'إذا جانتا وثيقتين', 95.40),
    ('s39.verify', 'طريق التحقق', 97.38),
    ('s40.darraji', 'الدراجي يكول', 102.38),
    ('s40.right_words', 'قرار اقتصادي', 104.37),
    ('s40.beat1', 'وكالة الأنباء العراقية نقلت', 109.75),
    ('s40.left_words', 'رياض التميمي', 113.14),
    ('s40.vs', 'الحقيبة راحت لكتلة خدمات', 114.37),
    ('s41.thread_r', 'والروايتان ممكن يجتمعان', 119.37),
    ('s41.right', 'تحضير بدأ', 120.50),
    ('s41.thread_l', 'وتخصيص الحقيبة', 122.49),
    ('s41.left', 'تحالف خدمات', 125.50),
    ('s41.knot', 'هيئته القيادية', 126.74),
    ('s41.verdict', 'سؤال التخصيص مشروع', 130.13),
    ('rehook.ch06_budget_stakes', 'ورواية التخصيص', 131.36),
    ('s42.box', 'ولادة الوزارة', 137.11),
    ('s42.check', 'يمس الموازنة مباشرة', 139.00),
    ('s42.vote', 'قاطعت الجلسة', 142.87),
    ('s42.minister', 'بيوم التصويت', 143.63),
    ('s43.name', 'ومنو يقودها', 144.48),
    ('s43.reconstruction', 'وزير سابق للإعمار', 145.99),
    ('s43.industry', 'وزير للصناعة', 149.48),
    ('s43.beat1', 'التصنيع الحربي من ألفين', 154.10),
    ('s43.beat2', 'ألغت المحكمة الاتحادية', 156.74),
    ('s43.year2022', 'ألفين واثنين وعشرين، بعد', 159.48),
    ('s43.masters', 'وعنده ماجستير', 163.35),
    ('s43.beat3', 'حسب ملف الترشيح', 169.11),
    ('s44.digital', 'بالأمن السيبراني والبوابات الذكية', 171.75),
    ('s44.military', 'مستشار فني لرئيس الوزراء', 173.73),
    ('s44.sudani_term', 'السوداني من تشرين الثاني', 176.09),
    ('s44.overlap_story', 'بداية النقاش من رواية', 181.09),
    ('s44.adviser', 'تداخلت ويا بدايتها', 186.09),
    ('s44.sep2025', 'لحد أيلول ألفين وخمسة', 188.83),
    ('s44.verdict', 'خلفية تقنية', 192.60),
    ('s44.tail1', 'الفريق الفني اللي وياه', 198.46),
    ('s44.political_cost', 'بس كلفة الإنشاء السياسية', 199.97),
]


class Chapter06(ChapterDriver):
    chapter_id = "ch06"
    asr_file = "cues-ch05_07-asr.json"
    word_cues = CH06_WORD_CUES
    CAMERA_FOCUS_PUSHES = {
        "S37Timeline": focus(16.0, -10.0, 1.06, 0.65, extra_cues=("s37.revenue_q",)),
        "S38Overlap": focus(16.0, 10.0, 1.06, 0.65),
        "S39Study133": focus(18.0, -12.0, 1.07, 0.65),
        "S40TwoStories": focus(16.0, 10.0, 1.06, 0.65),
        "S42VoteFirstMinister": focus(20.0, 14.0, 1.08, 0.70),
        "S43CvMinistries": focus(18.0, -12.0, 1.07, 0.65),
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
        self.cue_sound("transition", label="ch06.s37_origin_timeline", at=self.cue_at("s37.road", 0.38))
        self.cue_sound("counter_tick", label="ch06.s39_study_133_pages", at=self.cue_at("s39.hero", 85.89))
        self.cue_sound("tension_swell", gain_db=-21.0, label="ch06.tension_two_stories", at=self.cue_at("s40.vs", 110.42))
        self.cue_sound("alert", label="ch06.s40_two_stories", at=self.cue_at("s40.vs", 110.42))
        self.cue_sound("riser", gain_db=-21.5, label="ch06.riser_budget_stakes", at=self.cue_at("rehook.ch06_budget_stakes", 127.47))
        self.cue_sound("stinger", label="ch06.rehook_budget_stakes", at=self.cue_at("rehook.ch06_budget_stakes", 127.47))
        self.cue_sound("hero_pop", label="ch06.s42_parliament_vote", at=self.cue_at("s42.check", 134.69))
        self.cue_sound("sub_drop", gain_db=-20.5, label="ch06.sub_drop_cv_verdict", at=self.cue_at("s44.digital", 167.40))
        self.cue_sound("stinger", label="ch06.s44_cv_verdict", at=self.cue_at("s44.digital", 167.40))

    def construct(self):
        self.run_standard_chapter()
        self.camera_focus_push(**self.outro_focus_kwargs(theta_deg=8.0))


CH07_WORD_CUES = [
    ('s45.question', 'أعلنت', 0.75),
    ('s45.huquq', 'حقوق', 2.26),
    ('s45.ishraqa', 'وإشراقة', 3.02),
    ('s45.abshir', 'وأبشر', 3.78),
    ('s45.badr', 'بدر', 5.76),
    ('s45.independents', 'ومستقلين', 6.52),
    ('s46.table', 'اعتراض', 10.38),
    ('s46.hero', 'على', 11.14),
    ('s46.reasons', 'الحكومة', 11.90),
    ('s46.beat1', 'وحدة شاغرة', 16.13),
    ('s46.beat2', 'توسّع إداري', 20.38),
    ('s47.seats', 'حضر', 25.01),
    ('s47.present', 'ميتين', 25.77),
    ('s47.total', 'تلثمية', 28.12),
    ('s47.absent', 'ثمانية', 30.01),
    ('s48.declared', 'ثمنطعش', 31.51),
    ('s48.beat1', 'كانون', 36.14),
    ('s48.q', 'فما', 39.25),
    ('s48.absent', 'الغايبين', 41.99),
    ('rehook.ch07_cost_stakes', 'كلفة تشكيلات هاي الوزارة', 43.88),
    ('s49.door', 'لباب', 46.24),
    ('s49.door_lab', 'محاصصة', 47.00),
    ('s49.posts', 'درجات', 47.76),
    ('s49.wanted', 'تقلل', 49.26),
    ('s50.who', 'وتضبط', 50.02),
    ('s50.trunk', 'وحذّرت', 50.86),
    ('s50.beat1', 'بسبعة', 55.01),
    ('s50.beat2', 'مباشرة بالصلاحيات', 59.74),
    ('s50.branches', 'الهيكل', 63.98),
    ('s50.dept', 'الجديد', 64.74),
    ('s50.leaves', 'يولّد', 65.50),
    ('s50.section', 'خمسة', 66.26),
    ('s51.departments', 'على', 67.02),
    ('s51.dozens', 'وعشرات', 67.78),
    ('s51.over75', 'وبعض', 68.54),
    ('s51.unit', 'وسبعين', 70.49),
    ('s51.transcript', 'المؤتمر', 72.75),
    ('s52.question', 'واستشهدت', 74.36),
    ('s52.cited', 'تسعمية', 75.49),
    ('s52.circulated', 'خمسمية', 78.99),
    ('s52.beat1', 'وما نكدر', 83.23),
    ('s52.clash', 'جديدة', 87.76),
    ('s52.beat2', 'بندوة المهندسين', 92.00),
    ('s52b.start300', 'تلثمية', 96.25),
    ('s52b.to600', 'ستمية', 97.38),
    ('s52b.question', 'تشمل', 99.74),
    ('s52b.staff4000', 'أربعة', 104.37),
    ('s53.building', 'نرجع', 107.11),
    ('s53.roof', 'الوزارة', 109.75),
    ('s53.crane', 'يهم', 112.49),
    ('s53.late', 'منين', 113.62),
    ('s53.budget27', 'بموازنة ألفين وسبعة وعشرين', 116.26),
    ('s53.beat1', 'وهنا تدخل', 120.50),
    ('rehook.ch07_pocket_tax', 'تظهر كلفة الوزارة', 122.11),
    ('s53e.beat0', 'الرسوم على التطبيقات', 124.75),
    ('s53e.discussed', 'بخمسطعش', 130.61),
    ('s53e.statement', 'بيان', 132.87),
    ('s53e.reports', 'تقارير', 137.87),
    ('s53e.two', 'روايتان', 140.98),
    ('s53e.update', 'تأجل', 144.85),
    ('s53e.beat1', 'وعشرين', 146.74),
    ('s53e.unvoted', 'تسعة وعشرين كانون الأول، لم', 149.86),
    ('s53b.draft', 'ما', 154.86),
    ('s53b.beat1', 'الخبير الاقتصادي', 159.48),
    ('s53b.ten', 'عشرة', 164.10),
    ('s53b.scope', 'الهاتف', 165.24),
    ('s53b.description', 'وصفها', 170.24),
    ('s53b.draft_note', 'الرسمي', 171.37),
    ('s53f.attrib', 'المرسومي', 172.22),
    ('s53f.fees', 'رسوم', 173.35),
    ('s53f.creators', 'وصناع', 174.86),
    ('s53f.norate', 'بلا', 175.72),
    ('s53c.article', 'تسعطعش', 178.73),
    ('s53c.attrib', 'استعراضه', 179.86),
    ('s53c.who', 'الوزراء', 180.72),
    ('s53c.retain', 'والاحتفاظ', 183.83),
    ('s53c.eighty', 'بثمانين', 184.59),
    ('s53c.includes', 'تشمل', 186.09),
    ('s53c.beat1', 'إلا بقانون', 191.85),
    ('s53c.general', 'عامة، مو إعلان إنها', 194.59),
    ('s53c.beat2', 'حصتها منها', 198.08),
    ('s53d.twenty', 'عشرين', 203.84),
    ('s53d.cancelled', 'بالحقيقة', 206.95),
    ('s53d.ten', 'العشرة', 209.97),
    ('s53d.basis', 'أساس', 212.33),
    ('s53d.tail1', 'يحتاج نص', 217.71),
    ('s53d.tail2', 'بديل أخف', 223.09),
    ('s53d.tail3', 'الفلوس وحدها', 226.58),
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
        "S53CArticle19Retain80": focus(18.0, -12.0, 1.07, 0.65),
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
        self.cue_sound("hero_pop", label="ch07.s45_boycott_blocs", at=self.cue_at("s45.question", 0.73))
        self.cue_sound("counter_tick", label="ch07.s47_attendance_261", at=self.cue_at("s47.present", 24.93))
        self.cue_sound("riser", gain_db=-21.0, label="ch07.riser_cost_stakes", at=self.cue_at("rehook.ch07_cost_stakes", 42.32))
        self.cue_sound("stinger", label="ch07.rehook_cost_stakes", at=self.cue_at("rehook.ch07_cost_stakes", 42.32))
        self.cue_sound("tension_swell", gain_db=-21.0, label="ch07.tension_yasiri_warning", at=self.cue_at("s50.trunk", 49.12))
        self.cue_sound("alert", label="ch07.s50_yasiri_warning", at=self.cue_at("s50.trunk", 49.12))
        self.cue_sound("counter_tick", label="ch07.s52_number_clash", at=self.cue_at("s52.cited", 73.42))
        self.cue_sound("tension_riser", gain_db=-21.0, label="ch07.riser_pocket_tax", at=self.cue_at("rehook.ch07_pocket_tax", 118.28))
        self.cue_sound("stinger", label="ch07.rehook_pocket_tax", at=self.cue_at("rehook.ch07_pocket_tax", 118.28))
        self.cue_sound("sub_drop", gain_db=-20.5, label="ch07.sub_drop_article19_retain80", at=self.cue_at("s53c.eighty", 181.08))
        self.cue_sound("alert", label="ch07.s53c_article19_retain80", at=self.cue_at("s53c.eighty", 181.08))
        self.cue_sound("stinger", label="ch07.s53d_tax_20_vs_10", at=self.cue_at("s53d.cancelled", 203.27))

    def construct(self):
        self.run_standard_chapter()
        self.camera_focus_push(**self.outro_focus_kwargs())


CH08_WORD_CUES = [
    ('s54.lead1', 'انتقل إلها', 0.38),
    ('s54.from_zero', 'من الصفر', 4.15),
    ('s54.five_entities', 'خمس جهات', 8.77),
    ('s54.beat1', 'ومديرية الذكاء الاصطناعي', 13.40),
    ('s54.beat2', 'والخامسة هيئة البحث العلمي', 18.50),
    ('s54.beat3', 'ويا كل جهة', 23.02),
    ('s55.seven_fields', 'سبع دوائر جديدة', 28.02),
    ('s55.work_fields', 'مجالات عمل', 30.76),
    ('s55.beat1', 'وملاك وميزانية', 35.76),
    ('s55.three_groups', 'والحوكمة وتبسيط الإجراءات', 40.86),
    ('s55.beat2', 'والكتاب المنقول', 45.49),
    ('rehook.ch08_turning_point', 'وهنا نوصل لأكبر نقطة تحوّل بالقصة كلها', 50.49),
    ('s55.beat3', 'كوادر هيئة البحث العلمي', 54.62),
    ('s55.beat4', 'بلا جدول ملاك منشور', 59.58),
    ('s56.company', 'الشركة العامة للأنظمة الإلكترونية', 65.21),
    ('s56.industry', 'شنو مصيرها', 66.82),
    ('s57.staff', 'تنتقل بملاكاتها', 67.95),
    ('s57.assets', 'وأصولها ومقراتها', 68.71),
    ('s59.pm_office', 'تابعة لوزارة الصناعة والمعادن', 73.71),
    ('s59.nsa', 'لتجهيز فروع شركة', 76.82),
    ('s60.transferred', 'أكو نقل مقرر', 80.32),
    ('s61.one_roof', 'الجديد هو جمع أدوات', 82.58),
    ('s61.clear_powers', 'قوة إذا الصلاحيات واضحة', 85.32),
    ('s62.disappeared', 'واختفاء «العلوم والتكنولوجيا»', 89.19),
    ('s62.science_tech', 'بلا تفسير رسمي منشور', 91.45),
    ('s65.not_cosmetic', 'ما جان تفصيل شكلي', 93.06),
    ('s65.link', 'لأن اسم العلوم', 95.70),
    ('s65.beat1', 'بالوزارة الجديدة', 98.06),
    ('s65.beat2', 'وهنا أزمة العلوم', 101.08),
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
        self.cue_sound("hero_pop", label="ch08.s54_five_entities", at=self.cue_at("s54.five_entities", 7.71))
        self.cue_sound("counter_tick", label="ch08.s55_seven_fields", at=self.cue_at("s55.seven_fields", 27.30))
        self.cue_sound("riser", gain_db=-21.5, label="ch08.riser_turning_point", at=self.cue_at("rehook.ch08_turning_point", 52.29))
        self.cue_sound("stinger", label="ch08.rehook_turning_point", at=self.cue_at("rehook.ch08_turning_point", 52.29))
        self.cue_sound("transition", label="ch08.s56_general_company", at=self.cue_at("s56.company", 66.90))
        self.cue_sound("sub_drop", gain_db=-20.5, label="ch08.sub_drop_science_disappeared", at=self.cue_at("s62.disappeared", 90.88))
        self.cue_sound("alert", label="ch08.s62_science_disappeared", at=self.cue_at("s62.disappeared", 90.88))
        self.cue_sound("stinger", label="ch08.s65_not_cosmetic", at=self.cue_at("s65.not_cosmetic", 95.13))

    def construct(self):
        self.run_standard_chapter()
        self.camera_focus_push(**self.outro_focus_kwargs())


CH09_WORD_CUES = [
    ('s66.no_explanation', 'العراق جانت عنده وزارة للعلوم', 0.00),
    ('s67.founded_2003', 'والتكنولوجيا من ألفين وتلاثة', 1.89),
    ('s68.merged_2015', 'اندمجت', 3.87),
    ('s68.higher_ed', 'التعليم العالي', 4.63),
    ('s68.beat1', 'وقتها', 9.63),
    ('s69.nine_years', 'وبقى الدمج بلا تثبيت', 12.36),
    ('s70.law17', 'قانون سبعطعش', 15.76),
    ('s70.published_jul', 'عليه بأيار واننشر باثنين', 18.50),
    ('s70.authority', 'هيئة البحث العلمي', 22.37),
    ('s71.four_thousand', 'أربعة آلاف', 26.99),
    ('s71.beat1', 'مختلفين', 32.37),
    ('s71.beat2', 'قرار بنقل الهيئة', 37.75),
    ('s72.protests', 'بمظاهرات', 43.12),
    ('s72.jadriya', 'بالجادرية', 43.88),
    ('s72.beat1', 'بعدها أصدر رئيس الوزراء', 48.60),
    ('s72.beat2', 'وامتيازات المنقولين', 53.23),
    ('s73.pm_guarantee', 'تبقى كاملة', 53.99),
    ('s73.not_law', 'التوجيه مو قانون', 58.23),
    ('s74.court_case', 'طعن قضائي', 60.11),
    ('s74.how_transfer', 'شلون تنقل هيئة', 65.49),
    ('s74.minister_turn', 'وبنفس الوقت، الوزير', 68.98),
    ('s76.research_future', 'البحث العلمي', 72.48),
    ('s76.beat1', 'يجيب ربح سريع', 77.10),
    ('s76.beat2', 'حصة العلوم', 80.87),
    ('s76.beat3', 'ربح سريع', 84.36),
    ('s76.long_term', 'طويل الأمد', 85.87),
    ('rehook.ch09_practical_wall', 'أكو مفاجأة أكبر تنتظركم بالتطبيق العملي', 89.37),
    ('s76.tail1', 'بجدار الدفع الإلكتروني', 93.99),
    ('s76.tail1b', 'لا العائد الضريبي', 99.37),
    ('s76.tail2', 'يحسم غطاءها وكلفتها', 104.37),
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
        self.cue_sound("alert", label="ch09.s66_no_explanation", at=self.cue_at("s66.no_explanation", 0.00))
        self.cue_sound("transition", label="ch09.s67_founded_2003", at=self.cue_at("s67.founded_2003", 2.01))
        self.cue_sound("counter_tick", label="ch09.s69_nine_years", at=self.cue_at("s69.nine_years", 13.03))
        self.cue_sound("counter_tick", label="ch09.s71_four_thousand", at=self.cue_at("s71.four_thousand", 27.22))
        self.cue_sound("hero_pop", label="ch09.s72_jadriya_protests", at=self.cue_at("s72.protests", 43.59))
        self.cue_sound("tension_swell", gain_db=-21.0, label="ch09.tension_court_challenge", at=self.cue_at("s74.court_case", 60.63))
        self.cue_sound("sub_drop", gain_db=-20.5, label="ch09.sub_drop_court_challenge", at=self.cue_at("s74.court_case", 60.63))
        self.cue_sound("stinger", label="ch09.s74_court_challenge", at=self.cue_at("s74.court_case", 60.63))
        self.cue_sound("tension_riser", gain_db=-21.0, label="ch09.riser_practical_wall", at=self.cue_at("rehook.ch09_practical_wall", 87.94))
        self.cue_sound("stinger", label="ch09.rehook_practical_wall", at=self.cue_at("rehook.ch09_practical_wall", 87.94))

    def construct(self):
        self.run_standard_chapter()
        self.camera_focus_push(**self.outro_focus_kwargs(theta_deg=8.0))


CH10_WORD_CUES = [
    ('rehook.ch10_peak_payoff', 'وهنا ننتقل للاختبار الأهم', 0.00),
    ('s77.beat1', 'لو لا', 4.62),
    ('s77.disconnect', 'وينقطع الاتصال', 10.00),
    ('s78.obstacles', 'اتصال المواطن', 13.12),
    ('s78.beat1', 'أول خطوة', 17.27),
    ('s78.beat2', 'عليها صدك', 21.51),
    ('s79.paper', 'تعال راجع بالورق', 25.76),
    ('s80.gateways', 'Stripe و PayPal', 30.48),
    ('s80.beat1', 'فحسابه ما', 35.11),
    ('s81.two_layers', 'الدفع بواسطة كي', 39.73),
    ('s81.beat1', 'رسمياً واحداً', 45.49),
    ('s81.qigateway', 'عمولة الدفع بواسطة كي', 50.96),
    ('s81.beat2', 'دينار', 55.87),
    ('s81.beat3', 'والربط والدعم', 60.97),
    ('s81b.sale_100k', 'بيع مية ألف', 65.97),
    ('s81b.cost_range', 'بواسطة كي يكلف بين', 68.98),
    ('s81c.plan_limits', 'فيبقى', 72.48),
    ('s81c.third_plan', 'التطبيق المصغّر', 78.23),
    ('s81c.beat1', 'فالكلفة الحقيقية', 83.71),
    ('rehook.ch10_real_cost', 'تعتمد على قناة البيع', 84.47),
    ('s81d.local', 'ثانياً، المحلي', 89.47),
    ('s81d.one_pct', 'عمولة البطاقة المحلية واحد', 92.10),
    ('s81d.beat1', 'يكلف ألف', 95.60),
    ('s81d.wallet_qr', 'وعبر محفظة', 99.06),
    ('s81d.beat2', 'الدفع ببطاقة', 101.85),
    ('s81d.beat3', 'المحلية', 107.54),
    ('s81d.five_hundred', 'يعني خمسمية دينار بس', 110.22),
    ('s81d2.small', 'ثالثاً، العملية الصغيرة', 113.72),
    ('s81d2.beat1', 'العمولة صفر', 118.13),
    ('s81d2.beat2', 'بسياسة إرجاع', 122.59),
    ('s81e.alternatives', 'قنوات كي', 127.21),
    ('s81e.beat1', 'مقارنة بقية', 132.59),
    ('s82.system4', 'نظام التجارة الإلكترونية', 137.97),
    ('s82.beat1', 'المستهلك وبيانات', 142.59),
    ('s82.beat2', 'وعشرين', 147.59),
    ('s83.dispute', 'بنزاع الدفع', 152.32),
    ('s83.beat1', 'البيانات والكهرباء والتبريد والقيادة', 156.94),
    ('s83.overlap', 'تزيد الكلفة والتداخل', 160.81),
    ('s83.out', 'للبيانات والقرار', 164.58),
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
        self.cue_sound("riser", gain_db=-21.0, label="ch10.riser_real_cost", at=self.cue_at("rehook.ch10_real_cost", 88.20))
        self.cue_sound("stinger", label="ch10.rehook_real_cost", at=self.cue_at("rehook.ch10_real_cost", 88.20))
        self.cue_sound("tension_swell", gain_db=-21.0, label="ch10.tension_payment_dispute", at=self.cue_at("s83.dispute", 157.26))
        self.cue_sound("alert", label="ch10.s83_payment_dispute", at=self.cue_at("s83.dispute", 157.26))

    def construct(self):
        self.run_standard_chapter()
        self.camera_focus_push(**self.outro_focus_kwargs())


CH11_WORD_CUES = [
    ('s84.ai_ground', 'الذكاء الاصطناعي والابتكار', 1.51),
    ('s84.data_q', 'جواب منشور: يا بيانات', 4.62),
    ('s84.power', 'الكهرباء والتبريد', 8.12),
    ('s85.who_leads', 'منو يقود المنظومة', 13.87),
    ('s85.region', 'العلاقة ويا الإقليم', 19.73),
    ('s86.slogan', 'تكامل مو تداخل', 21.61),
    ('s86.sanad', 'مصطفى سند', 24.35),
    ('s86.sovereignty', 'السيادة الرقمية', 28.98),
    ('s86.beat1', 'تنظم الاتصالات والإعلام', 32.47),
    ('s86.overlap', 'وحدها، يزيد التداخل', 35.11),
    ('s87.sensitive', 'بيانات حساسة', 38.60),
    ('s87.streams', 'جغرافية', 39.73),
    ('s90.unified_app', 'وبيانات مواطنين', 40.59),
    ('s88.sectoral', 'ضوابط قطاعية', 43.60),
    ('s88.dec17', 'وبسبعطعش كانون', 47.09),
    ('s92b.committee', 'اللجنة العليا', 49.83),
    ('s92b.framework', 'لحوكمة البيانات', 54.83),
    ('s92b.beat1', 'هل قراراتها ملزمة للوزارات', 59.46),
    ('s91.no_law', 'لحماية البيانات الشخصية', 62.85),
    ('s92.no_regulator', 'جهة رقابة مختصة', 67.10),
    ('s92.no_date', 'ولا تاريخ', 68.71),
    ('s89.who_sees', 'فمنو يطلع على البيانات', 70.22),
    ('s89.leaked', 'إذا تسربت', 72.85),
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
        self.cue_sound("transition", label="ch11.s84_ai_ground", at=self.cue_at("s84.ai_ground", 1.83))
        self.cue_sound("riser", gain_db=-21.5, label="ch11.riser_digital_sovereignty", at=self.cue_at("s86.sovereignty", 30.75))
        self.cue_sound("stinger", label="ch11.s86_digital_sovereignty", at=self.cue_at("s86.sovereignty", 30.75))
        self.cue_sound("hero_pop", label="ch11.s87_sensitive_data", at=self.cue_at("s87.sensitive", 41.42))
        self.cue_sound("tension_riser", gain_db=-21.0, label="ch11.rehook_unified_app", at=self.cue_at("s90.unified_app", 43.65))
        self.cue_sound("hero_pop", label="ch11.s90_unified_app", at=self.cue_at("s90.unified_app", 43.65))
        self.cue_sound("transition", label="ch11.s92b_data_governance", at=self.cue_at("s92b.framework", 59.26))
        self.cue_sound("sub_drop", gain_db=-20.5, label="ch11.rehook_no_privacy_law", at=self.cue_at("s91.no_law", 67.37))
        self.cue_sound("alert", label="ch11.s91_no_protection_law", at=self.cue_at("s91.no_law", 67.37))
        self.cue_sound("tension_swell", gain_db=-21.0, label="ch11.rehook_who_sees_data", at=self.cue_at("s89.who_sees", 74.48))
        self.cue_sound("stinger", label="ch11.s89_leak_accountability", at=self.cue_at("s89.leaked", 77.04))

    def construct(self):
        self.run_standard_chapter()
        self.camera_focus_push(**self.outro_focus_kwargs())


CH12_WORD_CUES = [
    ('s93.lead1', 'حجة المؤيدين', 0.38),
    ('s93.lead2', 'رأي خبير', 3.39),
    ('s93.necessity', 'ضرورة وطنية', 9.15),
    ('s93b.ahmed_kazem', 'وأحمد كاظم', 14.25),
    ('s93b.condition', 'صلاحيات واضحة', 19.25),
    ('s93b.beat1', 'النقل جانت', 23.50),
    ('s93b.beat2', 'ألفين وخمسة', 28.12),
    ('s94.no_budget', 'وبلا ميزانية مستقلة', 31.99),
    ('s95.no_minister', 'بلا وزير', 33.88),
    ('s96.dedicated', 'وزارة مخصصة', 36.24),
    ('s97.sig_law', 'قانون التوقيع الإلكتروني', 39.63),
    ('s97.thirteen_years', 'تلطعش سنة', 42.75),
    ('s98.instructions', 'تعليمات رقم واحد', 46.24),
    ('s98.beat1', 'وصدرت عن', 50.49),
    ('s99.market', 'بالسوق', 54.73),
    ('s100.competitor', 'نافس الوزير', 60.11),
    ('s101.draft', 'مشروع قانون الاقتصاد الرقمي', 63.98),
    ('s101.tail1', 'صلاحيات', 68.88),
    ('s101.tail_q', 'فايدة وزارة جديدة تبقى', 71.25),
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
        self.cue_sound("hero_pop", label="ch12.s93_national_necessity", at=self.cue_at("s93.necessity", 8.78))
        self.cue_sound("tension_swell", gain_db=-21.0, label="ch12.rehook_clear_powers", at=self.cue_at("s93b.condition", 19.53))
        self.cue_sound("riser", gain_db=-21.5, label="ch12.rehook_thirteen_years", at=self.cue_at("s97.thirteen_years", 45.05))
        self.cue_sound("counter_tick", label="ch12.s97_thirteen_years", at=self.cue_at("s97.thirteen_years", 45.05))
        self.cue_sound("transition", label="ch12.s98_instructions_2025", at=self.cue_at("s98.instructions", 48.73))
        self.cue_sound("hero_pop", label="ch12.s99_market_activation", at=self.cue_at("s99.market", 57.41))
        self.cue_sound("sub_drop", gain_db=-20.5, label="ch12.rehook_competitor_risk", at=self.cue_at("s100.competitor", 62.34))
        self.cue_sound("alert", label="ch12.s100_competitor_risk", at=self.cue_at("s100.competitor", 62.34))
        self.cue_sound("stinger", label="ch12.s101_unsettled_draft", at=self.cue_at("s101.draft", 66.29))

    def construct(self):
        self.run_standard_chapter()
        self.camera_focus_push(**self.outro_focus_kwargs(theta_deg=8.0))


CH13_WORD_CUES = [
    ('s102.gtmi', 'قبل الحكم', 0.00),
    ('s102.beat1', 'متوسط بسيط', 4.25),
    ('s102.beat2', 'العراق بمؤشر البنك الدولي', 8.87),
    ('s102.score', 'ستة وأربعين', 13.12),
    ('s102.beat3', 'والعراق منها', 18.87),
    ('s102.beat4', 'وبيانات منشورة عن', 19.73),
    ('s102b.core', 'بالأنظمة الأساسية', 25.48),
    ('s103.services', 'وبتقديم الخدمات', 27.47),
    ('s105.engagement', 'بمشاركة المواطنين', 30.21),
    ('s104.enablers', 'وبالممكنات', 34.83),
    ('s104.skills', 'والمهارات والابتكار', 37.95),
    ('s107.gap', 'الفجوة حوكمة', 42.19),
    ('s108.saudi', 'السعودية فوك تسعة وتسعين', 47.19),
    ('s108.jordan', 'والأردن فوك واحد وتسعين', 50.31),
    ('s106.rounded', 'أرقام المحاور مقرّبة', 53.33),
    ('s106.beat1', 'وسبعة وتسعين اقتصاداً', 57.20),
    ('s106.beat2', 'والمجموعة تصنيف أداء', 58.43),
    ('s109.jordan_model', 'والأردن غيّر اسم وزارة الاتصالات', 63.05),
    ('s109.beat1', 'وبقت سياسات الاتصالات', 68.05),
    ('s109.beat1b', 'وزارة ثانية', 71.17),
    ('s109.still_has', 'ومع هذا، عنده', 74.66),
    ('s109.beat2', 'مو نسخة طبق الأصل', 77.68),
    ('s109.lesson', 'جهة وحدة تقود', 82.68),
    ('s110.benchmark', 'المعيار اللي راح نقيس', 86.93),
    ('s110.tail1', 'مو هدف الإيرادات وحده', 90.04),
    ('s110.tail2', 'وقانون ما انحسم', 95.04),
    ('s110.tail_end', 'إنها تخلص', 97.68),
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
        _s13.S104Enablers36, _s13.S107RealProblem, _s13.S108SaudiJordan,
        _s13.S106CoreAndTotal, _s13.S109JordanOneEntity, _s13.S110Benchmark,
    )

    RETENTION_BEATS = (
        ("s102.score", "ch13.rehook_gtmi_score", "benchmark_rehook_ch13"),
        ("s107.gap", "ch13.rehook_governance_gap", "sub_drop_ch13"),
        ("s109.lesson", "ch13.rehook_single_entity", "tension_rise_ch13"),
    )

    def cue_chapter_sfx(self):
        self.cue_sound("tension_swell", gain_db=-21.5, label="ch13.rehook_gtmi_score", at=self.cue_at("s102.score", 13.82))
        self.cue_sound("counter_tick", label="ch13.s102_gtmi_46_4", at=self.cue_at("s102.score", 13.82))
        self.cue_sound("sub_drop", gain_db=-20.5, label="ch13.rehook_governance_gap", at=self.cue_at("s107.gap", 48.46))
        self.cue_sound("alert", label="ch13.s107_governance_gap", at=self.cue_at("s107.gap", 48.46))
        self.cue_sound("counter_tick", label="ch13.s106_core_total_3d", at=self.cue_at("s106.rounded", 58.92))
        self.cue_sound("hero_pop", label="ch13.s108_saudi_jordan", at=self.cue_at("s108.saudi", 53.01))
        self.cue_sound("tension_riser", gain_db=-21.0, label="ch13.rehook_single_entity", at=self.cue_at("s109.lesson", 89.69))
        self.cue_sound("transition", label="ch13.s109_single_entity", at=self.cue_at("s109.lesson", 89.69))
        self.cue_sound("stinger", label="ch13.s110_benchmark", at=self.cue_at("s110.benchmark", 93.61))

    def construct(self):
        self.run_standard_chapter()
        self.camera_focus_push(**self.outro_focus_kwargs())


CH14_WORD_CUES = [
    ('s111.three_tests', 'بالاختبارات الثلاثة', 0.75),
    ('s111.docs', 'بالوثائق المنشورة', 3.49),
    ('s111.hanging', 'أو الوعود المعلّقة بلا', 6.51),
    ('s118.account', 'أولاً، الحساب', 10.51),
    ('s118.million_150', 'للمية وخمسين مليون دولار', 16.26),
    ('s118.audit', 'كشفاً مالياً مدققاً', 19.00),
    ('s118.beat1', 'دورة مالية سنوية كاملة', 23.63),
    ('s113.three_months', 'وعد الثلاثة أشهر', 28.25),
    ('s113.published_docs', 'ومسودة قانون الوزارة', 29.86),
    ('s112.feasibility', 'ودراسة الجدوى المنشورة', 34.86),
    ('s115.draft_law', 'يحسم الصلاحيات', 38.73),
    ('s116.protect', 'ويحمي البيانات والباحثين', 42.22),
    ('s116.beat1', 'وإذا انكتبت وما انشرت', 47.60),
    ('s117.transparency', 'الشفافية ما تحققت', 50.34),
    ('s117.hosted', 'تشرين الثاني، باستضافة لجنة', 52.98),
    ('s114.hundred_days', 'خطة مية يوم', 56.47),
    ('s114.committee', 'بمقدمة التشريعات اللازمة', 61.47),
    ('s117b.start_end', 'بدايتها ونهايتها', 63.46),
    ('s119.transaction', 'وثالثاً، المعاملة', 66.57),
    ('s120.comments', 'بالتعليقات', 69.31),
    ('s120.mobile', 'من الموبايل بلا ورق', 71.30),
    ('s122.verdict', 'الحكم بالنتائج', 75.92),
    ('s122.no_law', 'ولا كلفة معلنة', 81.30),
    ('s123.year_2015', 'بدمج ألفين وخمسطعش', 86.68),
    ('s123.risk', 'الخطر اليوم نفسه', 90.17),
    ('s121.return', 'وبالمتابعة', 93.19),
    ('s121.budget', 'والموازنة بنصها الرسمي', 94.04),
    ('s121.settlement', 'الدفع عليك', 98.67),
    ('s121.unit_cost', 'وكلفة التشكيلات من الموازنة', 101.40),
    ('s121.beat1', 'ثبتت تشكيلات ومناصب', 104.80),
    ('s121b.who_pays', 'منو يدفع', 109.80),
    ('s121b.who_benefits', 'منو يستفيد', 111.03),
    ('s121b.equation', 'تنقلب المعادلة', 115.28),
    ('s124.end_bridge', 'وبالفيديو الجاي', 119.15),
    ('s124.followup', 'كدامكم خطوة بخطوة', 124.15),
    ('s124.out', 'يرجّعك للورق', 128.30),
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
        self.cue_sound("riser", gain_db=-21.5, label="ch14.rehook_three_tests", at=self.cue_at("s111.three_tests", 0.77))
        self.cue_sound("hero_pop", label="ch14.s111_three_tests", at=self.cue_at("s111.three_tests", 0.77))
        self.cue_sound("tension_riser", gain_db=-21.0, label="ch14.rehook_transparency_gap", at=self.cue_at("s117.transparency", 51.10))
        self.cue_sound("alert", label="ch14.s117_transparency_gap", at=self.cue_at("s117.transparency", 51.10))
        self.cue_sound("counter_tick", label="ch14.s114_hundred_days", at=self.cue_at("s114.hundred_days", 57.32))
        self.cue_sound("sub_drop", gain_db=-20.5, label="ch14.rehook_results_verdict", at=self.cue_at("s122.verdict", 77.07))
        self.cue_sound("stinger", label="ch14.s122_results_verdict", at=self.cue_at("s122.verdict", 77.07))
        self.cue_sound("counter_tick", label="ch14.s123_year_2015_warning", at=self.cue_at("s123.year_2015", 87.99))
        self.cue_sound("tension_swell", gain_db=-21.0, label="ch14.rehook_who_pays_payoff", at=self.cue_at("s121b.who_pays", 111.45))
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
