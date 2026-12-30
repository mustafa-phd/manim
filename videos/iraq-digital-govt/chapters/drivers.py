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
    ('s01.iraq_pass', 'بوعود عراق باس', 5.41),
    ('s01.cloud', 'الحوسبة السحابية', 6.75),
    ('s01.google_cloud', 'كوكل كلاود', 8.24),
    ('s01.loop', 'تخلصك من', 8.99),
    ('s01.out', 'الورق', 9.74),
    ('s03.plate', 'لو رسوم يدعمها', 10.49),
    ('s03.q', 'ترفع كلفة التوصيل', 12.54),
    ('s03.lab', 'مناصب ومخصصات جديدة', 14.56),
    ('s03.out', 'هيام الياسري', 17.02),
    ('s05.plate', 'مقياس نضج الحكومة الرقمية', 21.59),
    ('s05.iraq.name', 'العراق', 22.88),
    ('s05.iraq.value', 'أقل من النصف', 23.63),
    ('s05.out', 'من مية', 24.92),
    ('s06.plate', 'انولدت الكتابة', 26.07),
    ('s06.clay', 'ألواح الطين', 27.23),
    ('s06.identity', 'وينحجى عن هوية', 30.41),
    ('s06.now', 'الدولة الرقمية', 34.00),
    ('s06.tag', 'بلا مصدر رسمي منشور', 34.90),
    ('s06.out', 'منو يستفيد', 38.92),
    ('s04.plate', 'الوزير محمد الدراجي', 39.75),
    ('s04.hero', 'الثانية بعد النفط', 45.57),
    ('s04.unit', 'بالمدخلات المالية', 46.73),
    ('s04.out', 'وبأي سنة', 50.84),
    ('s02.plate', 'الوزارة قائمة', 51.59),
    ('s02.doc', 'بقرار نيابي وقرار مجلس وزراء', 53.39),
    ('s02.hero', 'بلا قانون خاص منشور', 55.46),
    ('s02.beat1', 'نختبرها بثلاثة اختبارات', 59.27),
    ('s02.beat2', 'ونمر على أهدافها الأربعة', 65.52),
    ('s02.beat3', 'وقبل الحكم نسمع المؤيدين', 69.37),
    ('s02.out', 'أحمد كاظم', 73.82),
    ('s07.plate', 'البرلمان صوّت عليها', 74.57),
    ('s07.keep', 'الاقتصاد الرقمي والحوكمة', 78.62),
    ('s07.drop1', 'والعلوم', 79.73),
    ('s07.drop2', 'والتكنولوجيا', 80.48),
    ('s07.beat1', 'من الطين إلى النور', 86.64),
    ('s07.beat2', 'بلا مصدر رسمي منشور', 90.84),
    ('s07.q', 'والاسم مو زينة', 96.14),
    ('s07.out', 'صلاحياتها وكلفتها', 100.37),
    ('s08.plate', 'هاي الأهداف', 101.13),
    ('s08.beat1', 'وتوطين البيانات بسحابة وطنية', 106.54),
    ('s08.citizen', 'حماية بيانات المواطن', 112.67),
    ('s08.path', 'مو هدف رابع', 116.65),
    ('s08.door', 'توطين البيانات', 119.47),
    ('s08.out', 'والحوكمة', 120.22),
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
        self.cue_sound("tension_riser", gain_db=-21.0, label="ch01.tension_opening_loop", at=self.cue_at("s01.loop", 8.99))
        self.cue_sound("stinger", label="ch01.rehook_opening_loop", at=self.cue_at("s01.loop", 8.99))
        self.cue_sound("counter_tick", label="ch01.s05_gtmi_score", at=self.cue_at("s05.iraq.value", 23.63))
        self.cue_sound("hero_pop", label="ch01.s04_money_at_stake", at=self.cue_at("s04.hero", 45.57))
        self.cue_sound("sub_drop", gain_db=-20.5, label="ch01.sub_drop_no_law_590", at=self.cue_at("s02.hero", 55.46))
        self.cue_sound("alert", label="ch01.s02_no_law_590", at=self.cue_at("s02.hero", 55.46))
        self.cue_sound("tension_swell", gain_db=-21.0, label="ch01.tension_name_shrink", at=self.cue_at("s07.drop1", 79.73))
        self.cue_sound("stinger", label="ch01.s07_name_shrink", at=self.cue_at("s07.drop1", 79.73))
        self.cue_sound("transition", label="ch01.s08_four_goals_exit", at=self.cue_at("s08.door", 119.47))

    def construct(self):
        self.run_standard_chapter()
        self.camera_focus_push(**self.outro_focus_kwargs(zoom=1.05, phi_deg=12.0, theta_deg=-8.0))


CH02_WORD_CUES = [
    ('S09:هدف', 'هسه نختبرها هدف', 0.96),
    ('S09:الاستعداد', 'الاستعداد', 5.14),
    ('S09:لإطلاقه', 'لإطلاقه', 5.89),
    ('S09:خدمات', 'قائمة خدمات', 8.64),
    ('S10:وقبله', 'وقبله', 9.39),
    ('S10:بوابة', 'بوابة أور', 10.14),
    ('S12:نيسان', 'بنيسان', 14.04),
    ('S12:ألف', 'لألف', 16.34),
    ('S12:خدماتها', 'وثمانية وأربعين', 17.09),
    ('S12:اليوم', 'مو عدد اليوم', 23.08),
    ('S11:ورقية', 'وخدمة ورقية', 24.12),
    ('S11:إلكترونية', 'بوابة إلكترونية', 25.51),
    ('S11:beat1', 'والمركز الوطني', 29.54),
    ('S11:beat2', 'حسب التعليمات', 35.21),
    ('S11:نقل', 'داخل هالنقل صراحة', 38.04),
    ('S14:فالاختبار', 'فالاختبار', 40.15),
    ('S14:عراق', 'عراق باس', 40.90),
    ('S14:يوحّد', 'يوحّد أور', 41.65),
    ('S14:لو', 'لو', 42.40),
    ('S14:يكررها', 'يكررها', 43.15),
    ('S13:الاسم', 'الاسم', 43.90),
    ('S13:نفسه', 'نفسه', 44.65),
    ('S13:انستعمل', 'انستعمل', 45.40),
    ('S13:كورونا', 'لفحوص كورونا', 46.33),
    ('S13:شهاداتها', 'وشهاداتها', 47.17),
    ('rehook.ch02_zero_cash', 'بس السؤال الأهم بعده جاي', 50.03),
    ('S13:beat1', 'وأغلب الفلوس', 55.04),
    ('S15:الهدف', 'الهدف الثاني', 60.25),
    ('S15:صفر', 'صفر', 61.00),
    ('S15:نقد', 'نقد', 61.75),
    ('S15:بالحرف', 'إصدار العملة', 62.91),
    ('S15:تقليل', 'بيد البنك المركزي', 63.66),
    ('S16:تقني', 'تقني', 65.89),
    ('S16:الدينار', 'الدينار', 70.97),
    ('S16:الإلكتروني', 'الإلكتروني', 71.72),
    ('S16:البنك', 'الأداة النقدية', 74.49),
    ('S16:المركزي', 'مو بيد الوزارة', 75.25),
    ('S17:أيلول', 'أيلول', 77.16),
    ('S17:حوالي', 'حوالي', 79.53),
    ('S17:أربعة', 'أربعة', 80.28),
    ('S17:وتسعين', 'وتسعين', 81.03),
    ('S17:العملة', 'العملة', 81.78),
    ('S17:المصدرة', 'المصدرة', 82.53),
    ('S17:التداول', 'التداول', 85.41),
    ('S17:tail1', 'تقليل جبير للتعامل', 89.71),
    ('S17:مصارف', 'الثقة بالمصارف', 93.55),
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
        self.cue_sound("hero_pop", label="ch02.s09_iraq_pass", at=self.cue_at("S09:الاستعداد", 5.14))
        self.cue_sound("counter_tick", label="ch02.s12_total_1048", at=self.cue_at("S12:ألف", 16.34))
        self.cue_sound("alert", label="ch02.s14_unify_or_repeat", at=self.cue_at("S14:يوحّد", 41.65))
        self.cue_sound("tension_riser", gain_db=-21.0, label="ch02.riser_zero_cash", at=self.cue_at("rehook.ch02_zero_cash", 50.03))
        self.cue_sound("stinger", label="ch02.rehook_zero_cash", at=self.cue_at("rehook.ch02_zero_cash", 50.03))
        self.cue_sound("stinger", label="ch02.s15_zero_cash", at=self.cue_at("S15:صفر", 61.00))
        self.cue_sound("sub_drop", gain_db=-20.5, label="ch02.sub_drop_cash_94", at=self.cue_at("S17:وتسعين", 81.03))
        self.cue_sound("counter_tick", label="ch02.s17_cash_94", at=self.cue_at("S17:وتسعين", 81.03))

    def construct(self):
        self.run_standard_chapter()
        self.camera_focus_push(**self.outro_focus_kwargs())


CH03_WORD_CUES = [
    ('S18:توطين', 'توطين', 0.64),
    ('S18:البيانات', 'البيانات', 1.39),
    ('S18:سحابة', 'السحابة الوطنية', 6.58),
    ('S18:داخل', 'داخل', 8.43),
    ('S18:البلد', 'البلد', 9.18),
    ('S18:حماية', 'إرم بزنس', 10.83),
    ('S19:انفتح', 'المركز الوطني للتحول الرقمي', 11.81),
    ('S19:وعشرين', 'هو اللي', 12.77),
    ('S19:مذكرة', 'يوفرها', 13.52),
    ('S19:وطنية', 'للدوائر', 14.27),
    ('rehook.ch03_google_reality', 'وبثلاثة عشر كانون الأول', 15.02),
    ('S19b:اجتمع', 'اجتمع الوزير', 17.37),
    ('S19b:كوكل', 'مدير كوكل الإقليمي', 18.65),
    ('S19b:Commercis', 'Commercis البريطانية', 20.27),
    ('S19b:مذكرة', 'مذكرة تفاهم', 26.34),
    ('S19b:beat1', 'والطلب وحده', 30.82),
    ('S19b:وقّعت', 'وقّعت', 34.90),
    ('S19b:beat2', 'ومركز بيانات', 39.25),
    ('S19b:استعداد', 'استعدادها', 43.50),
    ('S19b:مشتغل', 'مشتغل', 46.91),
    ('S19b:ملزماً', 'ملزماً', 49.19),
    ('S20:تكملون', 'تكملون', 50.24),
    ('S20:الموجود', 'الموجود', 50.99),
    ('S20:خط ثاني بصفّه؟', 'خط ثاني بصفّه؟', 51.87),
    ('S20:يملك', 'يملك البيانات', 54.03),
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
        self.cue_sound("hero_pop", label="ch03.s18_data_localization", at=self.cue_at("S18:توطين", 0.64))
        self.cue_sound("transition", label="ch03.s19_national_cloud", at=self.cue_at("S19:مذكرة", 13.52))
        self.cue_sound("tension_riser", gain_db=-21.0, label="ch03.riser_google_reality", at=self.cue_at("rehook.ch03_google_reality", 15.02))
        self.cue_sound("stinger", label="ch03.rehook_google_reality", at=self.cue_at("rehook.ch03_google_reality", 15.02))
        self.cue_sound("tension_swell", gain_db=-21.0, label="ch03.tension_nonbinding_mou", at=self.cue_at("S19b:ملزماً", 49.19))
        self.cue_sound("sub_drop", gain_db=-20.5, label="ch03.sub_drop_nonbinding_mou", at=self.cue_at("S19b:ملزماً", 49.19))
        self.cue_sound("alert", label="ch03.s19b_nonbinding_mou", at=self.cue_at("S19b:ملزماً", 49.19))
        self.cue_sound("riser", gain_db=-21.5, label="ch03.riser_ownership_question", at=self.cue_at("S20:يملك", 54.03))
        self.cue_sound("stinger", label="ch03.s20_ownership_question", at=self.cue_at("S20:يملك", 54.03))

    def construct(self):
        self.run_standard_chapter()
        self.camera_focus_push(**self.outro_focus_kwargs(theta_deg=8.0))


CH04_WORD_CUES = [
    ('S21:lead1', 'الهدف الرابع', 0.35),
    ('S21:تقارير', 'نقلت تقارير', 4.73),
    ('S21:lead2', 'تشرين الأول', 6.60),
    ('S21:أربعة', 'أربعة', 10.11),
    ('S21:خمسة', 'خمسة', 15.30),
    ('S21:beat1', 'الرقم بوكالة', 19.95),
    ('S21:وستمية', 'وستمية', 24.80),
    ('S21b:الأرجح', 'الأرجح', 27.55),
    ('S21b:بالدينار', 'بالدينار', 31.87),
    ('S21b:ألف', 'ألف', 34.48),
    ('S21b:يساوي', 'يساوي', 35.56),
    ('S21b:ثلاثة', 'ثلاثة', 38.94),
    ('S21b:beat1', 'بعدين خمسة', 42.66),
    ('S21b:beat2', 'الأول بلا', 48.26),
    ('S21b:beat3', 'ثبّتوا العملة', 54.07),
    ('S22:عملياتها', 'عملياتها', 59.77),
    ('S22:مراكز', 'مراكز', 61.01),
    ('S22:خارج', 'خارج', 61.98),
    ('S22:البلاد', 'البلاد', 62.73),
    ('S22:التحصيل', 'التحصيل', 64.09),
    ('S24:إعلانات', 'إعلانات', 66.87),
    ('S24:ميديا', 'ميديا', 67.64),
    ('S24:beat1', 'توك ويوتيوب', 72.67),
    ('S24:بلا', 'بلا', 77.77),
    ('S24:مكاتب', 'مكاتب', 78.52),
    ('S24:تستحصل', 'الدولة ما جانت تستحصل', 81.14),
    ('S24:لبرّا', 'لبرّا', 84.52),
    ('rehook.ch04_math_twist', 'ولحد التسجيل ما ظهر تعريف', 85.38),
    ('S24:beat2', 'لو نشاط', 89.86),
    ('S24:beat2c', 'وهنا تنفتح المفاجأة', 94.35),
    ('S24:beat3', 'رقم معلن', 99.39),
    ('S24:beat4', 'وبعدها نشوف', 103.87),
    ('S24:beat5', 'نختبر أضيق', 109.09),
    ('S28:خمسة', 'خمسة', 114.31),
    ('S28:مو', 'مو', 116.03),
    ('S28:أرباح', 'أرباح', 116.78),
    ('S28:صافي', 'وحدة', 118.13),
    ('S29:خمسة', 'بإيرادات', 119.18),
    ('S29:هامش', 'هامش', 120.58),
    ('S29:ضريبة', 'قاعدة', 124.49),
    ('S29:الناتج', 'الناتج', 128.25),
    ('S29:مليون', 'مليون', 129.38),
    ('S29:عشرين', 'عشرين', 130.57),
    ('S29:مبيعات', 'لو كل المبيعات ربح', 133.00),
    ('S29b:المستحيل', 'المستحيل', 136.34),
    ('S29b:ثمانمية', 'ثمانمية', 137.09),
    ('S29b:beat1', 'مو توقع', 141.61),
    ('S29b:beat2', 'على نسبة', 146.14),
    ('S29b:أقل', 'أقل', 150.73),
    ('S29b:ينتقل', 'فشكد منها راح ينتقل', 154.34),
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
        self.cue_sound("counter_tick", label="ch04.s21_trade_jump", at=self.cue_at("S21:وستمية", 24.80))
        self.cue_sound("hero_pop", label="ch04.s21b_dinar_conversion", at=self.cue_at("S21b:يساوي", 35.56))
        self.cue_sound("alert", label="ch04.s22_outside_tax", at=self.cue_at("S22:التحصيل", 64.09))
        self.cue_sound("tension_riser", gain_db=-21.0, label="ch04.riser_math_twist", at=self.cue_at("rehook.ch04_math_twist", 85.38))
        self.cue_sound("stinger", label="ch04.rehook_math_twist", at=self.cue_at("rehook.ch04_math_twist", 85.38))
        self.cue_sound("counter_tick", label="ch04.s29_tax_math", at=self.cue_at("S29:الناتج", 128.25))
        self.cue_sound("sub_drop", gain_db=-20.5, label="ch04.sub_drop_impossible_840", at=self.cue_at("S29b:المستحيل", 136.34))
        self.cue_sound("stinger", label="ch04.s29b_impossible_840", at=self.cue_at("S29b:المستحيل", 136.34))

    def construct(self):
        self.run_standard_chapter()
        self.camera_focus_push(**self.outro_focus_kwargs())


CH05_WORD_CUES = [
    ('s32.ring', 'قارنوا', 0.00),
    ('s32.arc', 'غطى', 2.00),
    ('s32.centre', 'ثمانية', 2.81),
    ('s32.drop', 'الإيرادات', 4.41),
    ('s32.other_arc', 'وغير', 6.36),
    ('s32.leader', 'النفطية', 7.11),
    ('s32.other', 'خمسطعش', 7.86),
    ('s31.sheet', 'وبسعر', 8.61),
    ('s31.label', 'للمصارف', 9.88),
    ('s31.hero', 'ألف', 11.10),
    ('s31.unit', 'للدولار', 12.55),
    ('s33.year', 'غير', 13.30),
    ('s33.hero', 'أحدعش', 14.23),
    ('s33.approx', 'مليار', 14.98),
    ('s33.customs', 'المستحيل', 17.38),
    ('s33.beat1', 'النفط', 21.71),
    ('s33b.day', 'ميتين', 25.71),
    ('s33b.tax', 'فالأربعة', 28.27),
    ('s33b.beat1', 'أقل من', 29.57),
    ('s33b.half', 'نص', 30.32),
    ('s33b.one_pct', 'من واحد بالمية من', 32.28),
    ('rehook.ch05_customs_reality', 'واحد ونص بالمية', 35.41),
    ('s34.cables', 'والكمارك', 36.53),
    ('s34.box', 'وحدها', 37.28),
    ('s34.hero', 'وتريليونين', 39.43),
    ('s34.approx', 'أكثر', 43.14),
    ('s34.quay_gold', 'فإذا', 46.79),
    ('s34.quay_rest', 'المقصود', 47.54),
    ('s34.beat1', 'يتجاوز الكمارك', 52.51),
    ('s34.beat2', 'مفيد', 56.89),
    ('s34.threshold', 'منافسة النفط', 58.23),
    ('s34.beat3', 'العبء على منو', 62.30),
    ('S23:فرض', 'فرض', 66.35),
    ('S23:دعم', 'هم دعم رسوم محددة', 69.18),
    ('S23:ضرائب', 'ضرائب', 72.43),
    ('S23:رسوم', 'رسوم', 73.18),
    ('S23:قيمة', 'وما عدنا ضريبة قيمة', 75.33),
    ('S23:بقانون', 'بقانون', 78.46),
    ('S25:انفرض', 'انفرض', 82.43),
    ('S25:طلب', 'طلب', 83.52),
    ('S25:تنتقل', 'تنتقل', 84.27),
    ('S25:المواطن', 'المواطن', 86.55),
    ('S25:كلفة', 'إن الكلفة ما', 89.48),
    ('S26:بائع', 'بائع', 92.42),
    ('S26:ياخذ', 'ياخذ', 93.18),
    ('S26:دفع', 'دفع', 93.93),
    ('S26:الاستلام', 'الاستلام', 94.68),
    ('S26:beat1', 'عن الوزير', 98.47),
    ('S26:beat2', 'وبعشرة كانون', 103.16),
    ('S27:مية', 'مية', 107.21),
    ('S27:وخمسين', 'وخمسين', 107.96),
    ('S27:مليون', 'مليون', 108.71),
    ('S27:beat1', 'وحدة', 112.22),
    ('S27:توفير', 'توفير', 116.27),
    ('s35.title', 'نقارن', 119.55),
    ('s35.saving', 'التوفير', 120.95),
    ('s35.tax', 'وضريبة', 123.95),
    ('s35.baseline', 'بعيد', 127.91),
    ('s35.tower', 'كمارك', 128.92),
    ('s35.tower_lab', 'فوك', 130.37),
    ('s35.beat1', 'تنحسب', 134.61),
    ('cta.midroll_subscribe', 'فاشتركوا من هسه حتى توصلكم المقارنة', 139.40),
    ('s36.promise', 'خلصنا', 142.95),
    ('s36.useful', 'ممكن', 144.11),
    ('s36.second', 'للثانية', 145.85),
    ('s36.narrow', 'بالتعريف', 146.90),
    ('s36.which_law', 'فلوس، بأي قانون', 148.84),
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
        self.cue_sound("counter_tick", label="ch05.s31_exchange_rate", at=self.cue_at("s31.hero", 11.10))
        self.cue_sound("sub_drop", gain_db=-20.5, label="ch05.sub_drop_half_oil_day", at=self.cue_at("s33b.half", 30.32))
        self.cue_sound("alert", label="ch05.s33b_half_oil_day", at=self.cue_at("s33b.half", 30.32))
        self.cue_sound("tension_riser", gain_db=-21.0, label="ch05.riser_customs_reality", at=self.cue_at("rehook.ch05_customs_reality", 35.41))
        self.cue_sound("stinger", label="ch05.rehook_customs_reality", at=self.cue_at("rehook.ch05_customs_reality", 35.41))
        self.cue_sound("tension_swell", gain_db=-21.0, label="ch05.tension_tax_by_law", at=self.cue_at("S23:بقانون", 78.46))
        self.cue_sound("alert", label="ch05.s23_tax_by_law", at=self.cue_at("S23:بقانون", 78.46))
        self.cue_sound("riser", gain_db=-21.5, label="ch05.riser_customs_tower", at=self.cue_at("s35.tower", 128.92))
        self.cue_sound("stinger", label="ch05.s35_customs_tower", at=self.cue_at("s35.tower", 128.92))
        self.cue_sound("hero_pop", label="ch05.cta_midroll_subscribe", at=self.cue_at("cta.midroll_subscribe", 139.40))

    def construct(self):
        self.run_standard_chapter()
        self.camera_focus_push(**self.outro_focus_kwargs())


CH06_WORD_CUES = [
    ('s37.road', 'الاختبار الثاني', 0.38),
    ('s37.decision', 'ومنو يملك القرار والبيانات', 5.03),
    ('s37.apr', 'قرار نيابي', 10.11),
    ('s37.court_date', 'وبثلاثة عشر كانون الأول', 15.51),
    ('s37.sep', 'المحكمة الاتحادية', 18.59),
    ('s37.interest', 'الرد لأن شرط المصلحة', 22.75),
    ('s37.jun', 'للمادة ستة وثمانين', 26.69),
    ('s37.const_law', 'تشكيل الوزارات ووظائفها', 29.16),
    ('s37.procedural', 'الرد إجرائي، وما حسم', 32.67),
    ('s37.revenue_q', 'ومنو يجمع الإيراد', 36.57),
    ('s37.oct', 'خلال ثلاثة أشهر', 41.04),
    ('s37.no_start', 'فما نحسب شكد مر', 44.54),
    ('s38.invention', 'بداية ثابتة، الحساب اختراع', 46.65),
    ('s38.beat0', 'مو موعد قانوني ملزم', 50.15),
    ('s38.adviser', 'قصة الدراسة', 52.39),
    ('s38.beat1', 'دراسة معمقة أخذت', 57.23),
    ('s38.months', 'وحددها بسبعطعش لثمنطعش شهر', 59.99),
    ('s38.idea', 'الفكرة بدت', 63.25),
    ('s38.over_year', 'كال الدراسة أخذت أكثر', 66.14),
    ('s38.overlap', 'ثلاث مراحل ممكنة', 69.34),
    ('s38.badge', 'ما انشرحت لليوم', 72.49),
    ('s39.feasibility', 'دراسة الجدوى بحزيران', 74.12),
    ('s39.beat1', 'وأوصت بجهة متخصصة', 78.44),
    ('s39.prev_govt', 'السابقة، قبل حكومة علي', 82.16),
    ('s39.hero', 'مية وتلاثة وتلاثين صفحة', 85.84),
    ('s39.reported', 'بلا وثيقة منشورة', 87.34),
    ('s39.two', 'إذا جانتا وثيقتين', 91.23),
    ('s39.verify', 'طريق التحقق', 93.29),
    ('s40.darraji', 'الدراجي يكول', 98.63),
    ('s40.right_words', 'قرار اقتصادي', 100.80),
    ('s40.beat1', 'وكالة الأنباء العراقية نقلت', 105.51),
    ('s40.left_words', 'رياض التميمي', 109.14),
    ('s40.vs', 'الحقيبة راحت لكتلة خدمات', 110.36),
    ('s41.thread_r', 'والروايتان ممكن يجتمعان', 115.22),
    ('s41.right', 'تحضير بدأ', 116.44),
    ('s41.thread_l', 'وتخصيص الحقيبة', 118.56),
    ('s41.left', 'تحالف خدمات', 121.66),
    ('s41.knot', 'هيئته القيادية', 122.92),
    ('s41.verdict', 'سؤال التخصيص مشروع', 126.21),
    ('rehook.ch06_budget_stakes', 'ورواية التخصيص', 127.41),
    ('s42.box', 'ولادة الوزارة', 132.98),
    ('s42.check', 'يمس الموازنة مباشرة', 134.62),
    ('s42.vote', 'قاطعت الجلسة', 138.34),
    ('s42.minister', 'بيوم التصويت', 139.09),
    ('s43.name', 'ومنو يقودها', 139.95),
    ('s43.reconstruction', 'وزير سابق للإعمار', 141.49),
    ('s43.industry', 'وزير للصناعة', 145.03),
    ('s43.beat1', 'التصنيع الحربي من ألفين', 149.34),
    ('s43.beat2', 'ألغت المحكمة الاتحادية', 152.15),
    ('s43.year2022', 'ألفين واثنين وعشرين، بعد', 155.04),
    ('s43.masters', 'وعنده ماجستير', 159.04),
    ('s43.beat3', 'حسب ملف الترشيح', 164.83),
    ('s44.digital', 'بالأمن السيبراني والبوابات الذكية', 167.31),
    ('s44.military', 'مستشار فني لرئيس الوزراء', 169.45),
    ('s44.sudani_term', 'السوداني من تشرين الثاني', 172.07),
    ('s44.overlap_story', 'بداية النقاش من رواية', 177.20),
    ('s44.adviser', 'تداخلت ويا بدايتها', 182.04),
    ('s44.sep2025', 'لحد أيلول ألفين وخمسة', 185.04),
    ('s44.verdict', 'خلفية تقنية', 188.69),
    ('s44.tail1', 'الفريق الفني اللي وياه', 194.72),
    ('s44.political_cost', 'بس كلفة الإنشاء السياسية', 196.10),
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
        self.cue_sound("counter_tick", label="ch06.s39_study_133_pages", at=self.cue_at("s39.hero", 85.84))
        self.cue_sound("tension_swell", gain_db=-21.0, label="ch06.tension_two_stories", at=self.cue_at("s40.vs", 110.36))
        self.cue_sound("alert", label="ch06.s40_two_stories", at=self.cue_at("s40.vs", 110.36))
        self.cue_sound("riser", gain_db=-21.5, label="ch06.riser_budget_stakes", at=self.cue_at("rehook.ch06_budget_stakes", 127.41))
        self.cue_sound("stinger", label="ch06.rehook_budget_stakes", at=self.cue_at("rehook.ch06_budget_stakes", 127.41))
        self.cue_sound("hero_pop", label="ch06.s42_parliament_vote", at=self.cue_at("s42.check", 134.62))
        self.cue_sound("sub_drop", gain_db=-20.5, label="ch06.sub_drop_cv_verdict", at=self.cue_at("s44.digital", 167.31))
        self.cue_sound("stinger", label="ch06.s44_cv_verdict", at=self.cue_at("s44.digital", 167.31))

    def construct(self):
        self.run_standard_chapter()
        self.camera_focus_push(**self.outro_focus_kwargs(theta_deg=8.0))


CH07_WORD_CUES = [
    ('s45.question', 'أعلنت', 0.73),
    ('s45.huquq', 'حقوق', 1.99),
    ('s45.ishraqa', 'وإشراقة', 2.74),
    ('s45.abshir', 'وأبشر', 3.49),
    ('s45.badr', 'بدر', 5.49),
    ('s45.independents', 'ومستقلين', 6.24),
    ('s46.table', 'اعتراض', 10.11),
    ('s46.hero', 'على', 10.86),
    ('s46.reasons', 'الحكومة', 11.61),
    ('s46.beat1', 'وحدة شاغرة', 15.87),
    ('s46.beat2', 'توسّع إداري', 19.85),
    ('s47.seats', 'حضر', 24.18),
    ('s47.present', 'ميتين', 24.93),
    ('s47.total', 'تلثمية', 27.19),
    ('s47.absent', 'ثمانية', 28.94),
    ('s48.declared', 'ثمنطعش', 30.35),
    ('s48.beat1', 'كانون', 35.14),
    ('s48.q', 'فما', 38.02),
    ('s48.absent', 'الغايبين', 40.53),
    ('rehook.ch07_cost_stakes', 'كلفة تشكيلات هاي الوزارة', 42.30),
    ('s49.door', 'لباب', 44.36),
    ('s49.door_lab', 'محاصصة', 45.11),
    ('s49.posts', 'درجات', 46.03),
    ('s49.wanted', 'تقلل', 47.50),
    ('s50.who', 'وتضبط', 48.25),
    ('s50.trunk', 'وحذّرت', 49.09),
    ('s50.beat1', 'بسبعة', 53.28),
    ('s50.beat2', 'مباشرة بالصلاحيات', 58.12),
    ('s50.branches', 'الهيكل', 61.86),
    ('s50.dept', 'الجديد', 62.61),
    ('s50.leaves', 'يولّد', 63.36),
    ('s50.section', 'خمسة', 64.11),
    ('s51.departments', 'على', 64.86),
    ('s51.dozens', 'وعشرات', 65.61),
    ('s51.over75', 'وبعض', 66.36),
    ('s51.unit', 'وسبعين', 68.69),
    ('s51.transcript', 'المؤتمر', 70.69),
    ('s52.question', 'واستشهدت', 72.23),
    ('s52.cited', 'تسعمية', 73.38),
    ('s52.circulated', 'خمسمية', 76.87),
    ('s52.beat1', 'وما نكدر', 80.73),
    ('s52.clash', 'جديدة', 85.00),
    ('s52.beat2', 'بندوة المهندسين', 89.02),
    ('s52b.start300', 'تلثمية', 93.11),
    ('s52b.to600', 'ستمية', 95.92),
    ('s52b.question', 'تشمل', 96.67),
    ('s52b.staff4000', 'أربعة', 100.90),
    ('s53.building', 'نرجع', 103.52),
    ('s53.roof', 'الوزارة', 106.22),
    ('s53.crane', 'يهم', 108.94),
    ('s53.late', 'منين', 111.02),
    ('s53.budget27', 'بموازنة ألفين وسبعة وعشرين', 112.41),
    ('s53.beat1', 'وهنا تدخل', 116.61),
    ('rehook.ch07_pocket_tax', 'تظهر كلفة الوزارة', 118.22),
    ('s53e.beat0', 'الرسوم على التطبيقات', 120.89),
    ('s53e.discussed', 'بخمسطعش', 126.68),
    ('s53e.statement', 'بيان', 128.84),
    ('s53e.reports', 'تقارير', 134.00),
    ('s53e.two', 'روايتان', 137.25),
    ('s53e.update', 'تأجل', 141.23),
    ('s53e.beat1', 'وعشرين', 145.59),
    ('s53e.unvoted', 'تسعة وعشرين كانون الأول، لم', 146.34),
    ('s53b.draft', 'ما', 150.79),
    ('s53b.beat1', 'الخبير الاقتصادي', 155.55),
    ('s53b.ten', 'عشرة', 160.47),
    ('s53b.scope', 'الهاتف', 161.65),
    ('s53b.description', 'وصفها', 166.84),
    ('s53b.draft_note', 'الرسمي', 168.01),
    ('s53f.attrib', 'المرسومي', 168.92),
    ('s53f.fees', 'رسوم', 170.16),
    ('s53f.creators', 'وصناع', 171.82),
    ('s53f.norate', 'بلا', 172.75),
    ('s53c.article', 'تسعطعش', 175.79),
    ('s53c.attrib', 'استعراضه', 176.93),
    ('s53c.who', 'الوزراء', 177.85),
    ('s53c.retain', 'والاحتفاظ', 181.32),
    ('s53c.eighty', 'بثمانين', 182.07),
    ('s53c.includes', 'تشمل', 184.10),
    ('s53c.beat1', 'إلا بقانون', 189.56),
    ('s53c.general', 'عامة، مو إعلان إنها', 192.15),
    ('s53c.beat2', 'حصتها منها', 195.43),
    ('s53d.twenty', 'عشرين', 200.59),
    ('s53d.cancelled', 'بالحقيقة', 204.08),
    ('s53d.ten', 'العشرة', 207.05),
    ('s53d.basis', 'أساس', 209.36),
    ('s53d.tail1', 'يحتاج نص', 214.57),
    ('s53d.tail2', 'بديل أخف', 219.67),
    ('s53d.tail3', 'الفلوس وحدها', 222.83),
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
        self.cue_sound("riser", gain_db=-21.0, label="ch07.riser_cost_stakes", at=self.cue_at("rehook.ch07_cost_stakes", 42.30))
        self.cue_sound("stinger", label="ch07.rehook_cost_stakes", at=self.cue_at("rehook.ch07_cost_stakes", 42.30))
        self.cue_sound("tension_swell", gain_db=-21.0, label="ch07.tension_yasiri_warning", at=self.cue_at("s50.trunk", 49.09))
        self.cue_sound("alert", label="ch07.s50_yasiri_warning", at=self.cue_at("s50.trunk", 49.09))
        self.cue_sound("counter_tick", label="ch07.s52_number_clash", at=self.cue_at("s52.cited", 73.38))
        self.cue_sound("tension_riser", gain_db=-21.0, label="ch07.riser_pocket_tax", at=self.cue_at("rehook.ch07_pocket_tax", 118.22))
        self.cue_sound("stinger", label="ch07.rehook_pocket_tax", at=self.cue_at("rehook.ch07_pocket_tax", 118.22))
        self.cue_sound("sub_drop", gain_db=-20.5, label="ch07.sub_drop_article19_retain80", at=self.cue_at("s53c.eighty", 182.07))
        self.cue_sound("alert", label="ch07.s53c_article19_retain80", at=self.cue_at("s53c.eighty", 182.07))
        self.cue_sound("stinger", label="ch07.s53d_tax_20_vs_10", at=self.cue_at("s53d.cancelled", 204.08))

    def construct(self):
        self.run_standard_chapter()
        self.camera_focus_push(**self.outro_focus_kwargs())


CH08_WORD_CUES = [
    ('s54.lead1', 'انتقل إلها', 0.33),
    ('s54.from_zero', 'من الصفر', 3.66),
    ('s54.five_entities', 'خمس جهات', 7.70),
    ('s59.pm_office', 'من مكتب رئيس الوزراء ثلاثة', 8.79),
    ('s59.beat1', 'ومديرية الذكاء الاصطناعي', 12.53),
    ('s59.nsa', 'ومن مستشارية الأمن القومي', 15.23),
    ('s59.beat2', 'والخامسة هيئة البحث العلمي', 18.49),
    ('s59.beat3', 'ويا كل جهة', 22.48),
    ('s55.seven_fields', 'سبع دوائر جديدة', 27.28),
    ('s55.work_fields', 'مجالات عمل', 29.81),
    ('s55.beat1', 'وملاك وميزانية', 34.56),
    ('s55.three_groups', 'والحوكمة وتبسيط الإجراءات', 40.91),
    ('s55.beat2', 'والكتاب المنقول', 47.23),
    ('rehook.ch08_turning_point', 'وهنا نوصل لأكبر نقطة تحوّل بالقصة كلها', 52.27),
    ('s55.beat3', 'كوادر هيئة البحث العلمي', 55.98),
    ('s55.beat4', 'بلا جدول ملاك منشور', 60.86),
    ('s56.company', 'الشركة العامة للأنظمة الإلكترونية', 66.86),
    ('s56.industry', 'شنو مصيرها', 69.20),
    ('s57.staff', 'تنتقل بملاكاتها', 70.39),
    ('s57.assets', 'وأصولها ومقراتها', 71.18),
    ('s57.beat1', 'تابعة لوزارة الصناعة والمعادن', 76.35),
    ('s57.beat2', 'لتجهيز فروع شركة', 79.50),
    ('s60.transferred', 'أكو نقل مقرر', 82.91),
    ('s61.one_roof', 'الجديد هو جمع أدوات', 84.95),
    ('s61.clear_powers', 'قوة إذا الصلاحيات واضحة', 87.41),
    ('s62.disappeared', 'واختفاء «العلوم والتكنولوجيا»', 90.84),
    ('s62.science_tech', 'بلا تفسير رسمي منشور', 93.32),
    ('s65.not_cosmetic', 'ما جان تفصيل شكلي', 95.08),
    ('s65.link', 'لأن اسم العلوم', 97.21),
    ('s65.beat1', 'بالوزارة الجديدة', 99.14),
    ('s65.beat2', 'وهنا أزمة العلوم', 102.46),
]


class Chapter08(ChapterDriver):
    chapter_id = "ch08"
    asr_file = "cues-ch08_10-asr.json"
    word_cues = CH08_WORD_CUES
    CAMERA_FOCUS_PUSHES = {
        "S54NotFromZero": focus(18.0, -10.0, 1.07, 0.65),
        "S59WhereFrom": focus(18.0, 12.0, 1.07, 0.65),
        "S55SevenDirectorates": focus(24.0, -15.0, 1.08, 0.70),
        "S56TheCompany": focus(20.0, 14.0, 1.07, 0.65),
        "S62NameShrunk": focus(18.0, -12.0, 1.07, 0.65),
    }
    SHOTS = (
        _s08.S54NotFromZero, _s08.S59WhereFrom, _s08.S55SevenDirectorates,
        _s08.S56TheCompany, _s08.S57TransferScope, _s08.S60StandaloneOrMerged,
        _s08.S61ToolsExisted, _s08.S62NameShrunk, _s08.S65NotCosmetic,
    )
    RETENTION_BEATS = (
        ("rehook.ch08_turning_point", "ch08.rehook_turning_point", "trough_turn_3"),
    )

    def cue_chapter_sfx(self):
        self.cue_sound("hero_pop", label="ch08.s54_five_entities", at=self.cue_at("s54.five_entities", 7.70))
        self.cue_sound("counter_tick", label="ch08.s55_seven_fields", at=self.cue_at("s55.seven_fields", 27.28))
        self.cue_sound("riser", gain_db=-21.5, label="ch08.riser_turning_point", at=self.cue_at("rehook.ch08_turning_point", 52.27))
        self.cue_sound("stinger", label="ch08.rehook_turning_point", at=self.cue_at("rehook.ch08_turning_point", 52.27))
        self.cue_sound("transition", label="ch08.s56_general_company", at=self.cue_at("s56.company", 66.86))
        self.cue_sound("sub_drop", gain_db=-20.5, label="ch08.sub_drop_science_disappeared", at=self.cue_at("s62.disappeared", 90.84))
        self.cue_sound("alert", label="ch08.s62_science_disappeared", at=self.cue_at("s62.disappeared", 90.84))
        self.cue_sound("stinger", label="ch08.s65_not_cosmetic", at=self.cue_at("s65.not_cosmetic", 95.08))

    def construct(self):
        self.run_standard_chapter()
        self.camera_focus_push(**self.outro_focus_kwargs())


CH09_WORD_CUES = [
    ('s67.founded_2003', 'العراق جانت عنده وزارة للعلوم', 0.00),
    ('s67.beat1', 'والتكنولوجيا من ألفين وتلاثة', 2.01),
    ('s68.merged_2015', 'اندمجت', 4.12),
    ('s68.higher_ed', 'التعليم العالي', 4.93),
    ('s68.beat1', 'وقتها', 10.22),
    ('s69.nine_years', 'وبقى الدمج بلا تثبيت', 13.03),
    ('s70.law17', 'قانون سبعطعش', 15.94),
    ('s70.published_jul', 'عليه بأيار واننشر باثنين', 18.43),
    ('s70.authority', 'هيئة البحث العلمي', 22.24),
    ('s71.four_thousand', 'أربعة آلاف', 27.21),
    ('s71.beat1', 'مختلفين', 32.22),
    ('s71.beat2', 'قرار بنقل الهيئة', 37.76),
    ('s72.protests', 'بمظاهرات', 43.39),
    ('s72.jadriya', 'بالجادرية', 44.14),
    ('s72.beat1', 'بعدها أصدر رئيس الوزراء', 49.33),
    ('s72.beat2', 'وامتيازات المنقولين', 53.76),
    ('s73.pm_guarantee', 'تبقى كاملة', 54.54),
    ('s73.not_law', 'التوجيه مو قانون', 58.87),
    ('s74.court_case', 'طعن قضائي', 60.60),
    ('s74.how_transfer', 'شلون تنقل هيئة', 65.50),
    ('s74.minister_turn', 'وبنفس الوقت، الوزير', 68.85),
    ('s76.research_future', 'البحث العلمي', 72.26),
    ('s76.beat1', 'يجيب ربح سريع', 76.55),
    ('s76.beat2', 'حصة العلوم', 79.90),
    ('s76.beat3', 'ربح سريع', 83.09),
    ('s76.long_term', 'طويل الأمد', 84.48),
    ('rehook.ch09_practical_wall', 'أكو مفاجأة أكبر تنتظركم بالتطبيق العملي', 87.90),
    ('s76.tail1', 'بجدار الدفع الإلكتروني', 92.53),
    ('s76.tail1b', 'لا العائد الضريبي', 98.04),
    ('s76.tail2', 'يحسم غطاءها وكلفتها', 103.04),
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
        _s09.S67Founded2003, _s09.S68Merged2015, _s09.S69NineYears,
        _s09.S70Law17, _s09.S71FourThousand, _s09.S72Protests, _s09.S73PmGuarantee,
        _s09.S74CourtCase, _s09.S76ResearchFuture,
    )
    RETENTION_BEATS = (
        ("rehook.ch09_practical_wall", "ch09.rehook_practical_wall", "rehook_60_70"),
    )

    def cue_chapter_sfx(self):
        self.cue_sound("transition", label="ch09.s67_founded_2003", at=self.cue_at("s67.founded_2003", 0.00))
        self.cue_sound("counter_tick", label="ch09.s69_nine_years", at=self.cue_at("s69.nine_years", 13.03))
        self.cue_sound("counter_tick", label="ch09.s71_four_thousand", at=self.cue_at("s71.four_thousand", 27.21))
        self.cue_sound("hero_pop", label="ch09.s72_jadriya_protests", at=self.cue_at("s72.protests", 43.39))
        self.cue_sound("tension_swell", gain_db=-21.0, label="ch09.tension_court_challenge", at=self.cue_at("s74.court_case", 60.60))
        self.cue_sound("sub_drop", gain_db=-20.5, label="ch09.sub_drop_court_challenge", at=self.cue_at("s74.court_case", 60.60))
        self.cue_sound("stinger", label="ch09.s74_court_challenge", at=self.cue_at("s74.court_case", 60.60))
        self.cue_sound("tension_riser", gain_db=-21.0, label="ch09.riser_practical_wall", at=self.cue_at("rehook.ch09_practical_wall", 87.90))
        self.cue_sound("stinger", label="ch09.rehook_practical_wall", at=self.cue_at("rehook.ch09_practical_wall", 87.90))

    def construct(self):
        self.run_standard_chapter()
        self.camera_focus_push(**self.outro_focus_kwargs(theta_deg=8.0))


CH10_WORD_CUES = [
    ('rehook.ch10_peak_payoff', 'وهنا ننتقل للاختبار الأهم', 0.00),
    ('s77.beat1', 'لو لا', 4.36),
    ('s77.disconnect', 'وينقطع الاتصال', 9.67),
    ('s78.obstacles', 'اتصال المواطن', 12.80),
    ('s78.beat1', 'أول خطوة', 16.34),
    ('s78.beat2', 'عليها صدك', 20.33),
    ('s79.paper', 'تعال راجع بالورق', 24.43),
    ('s80.gateways', 'Stripe و PayPal', 29.75),
    ('s80.beat1', 'فحسابه ما', 34.42),
    ('s81.two_layers', 'الدفع بواسطة كي', 38.82),
    ('s81.beat1', 'رسمياً واحداً', 44.43),
    ('s81.qigateway', 'عمولة الدفع بواسطة كي', 49.56),
    ('s81.beat2', 'دينار', 54.02),
    ('s81.beat3', 'والربط والدعم', 59.47),
    ('s81b.sale_100k', 'بيع مية ألف', 64.39),
    ('s81b.cost_range', 'بواسطة كي يكلف بين', 66.99),
    ('s81c.plan_limits', 'فيبقى', 70.26),
    ('s81c.third_plan', 'التطبيق المصغّر', 76.34),
    ('s81c.beat1', 'فالكلفة الحقيقية', 81.67),
    ('rehook.ch10_real_cost', 'تعتمد على قناة البيع', 82.42),
    ('s81d.local', 'ثانياً، المحلي', 87.26),
    ('s81d.one_pct', 'عمولة البطاقة المحلية واحد', 90.03),
    ('s81d.beat1', 'يكلف ألف', 93.23),
    ('s81d.wallet_qr', 'وعبر محفظة', 96.17),
    ('s81d.beat2', 'الدفع ببطاقة', 98.61),
    ('s81d.beat3', 'المحلية', 103.94),
    ('s81d.five_hundred', 'يعني خمسمية دينار بس', 106.37),
    ('s81d2.small', 'ثالثاً، العملية الصغيرة', 109.65),
    ('s81d2.beat1', 'العمولة صفر', 114.30),
    ('s81d2.beat2', 'بسياسة إرجاع', 118.86),
    ('s81e.alternatives', 'قنوات كي', 123.47),
    ('s81e.beat1', 'مقارنة بقية', 128.27),
    ('s82.system4', 'نظام التجارة الإلكترونية', 133.49),
    ('s82.beat1', 'المستهلك وبيانات', 138.38),
    ('s82.beat2', 'وعشرين', 143.89),
    ('s83.dispute', 'بنزاع الدفع', 149.02),
    ('s83.beat1', 'البيانات والكهرباء والتبريد والقيادة', 154.05),
    ('s83.overlap', 'تزيد الكلفة والتداخل', 158.72),
    ('s83.out', 'للبيانات والقرار', 162.63),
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
        self.cue_sound("alert", label="ch10.s77_connection_drop", at=self.cue_at("s77.disconnect", 9.67))
        self.cue_sound("hero_pop", label="ch10.s80_gateways_blocked", at=self.cue_at("s80.gateways", 29.75))
        self.cue_sound("counter_tick", label="ch10.s81b_sale_100k_fee", at=self.cue_at("s81b.sale_100k", 64.39))
        self.cue_sound("riser", gain_db=-21.0, label="ch10.riser_real_cost", at=self.cue_at("rehook.ch10_real_cost", 82.42))
        self.cue_sound("stinger", label="ch10.rehook_real_cost", at=self.cue_at("rehook.ch10_real_cost", 82.42))
        self.cue_sound("tension_swell", gain_db=-21.0, label="ch10.tension_payment_dispute", at=self.cue_at("s83.dispute", 149.02))
        self.cue_sound("alert", label="ch10.s83_payment_dispute", at=self.cue_at("s83.dispute", 149.02))

    def construct(self):
        self.run_standard_chapter()
        self.camera_focus_push(**self.outro_focus_kwargs())


CH11_WORD_CUES = [
    ('s84.ai_ground', 'الذكاء الاصطناعي والابتكار', 1.83),
    ('s84.data_q', 'جواب منشور: يا بيانات', 5.37),
    ('s84.power', 'الكهرباء والتبريد', 9.18),
    ('s85.who_leads', 'منو يقود المنظومة', 14.93),
    ('s85.region', 'العلاقة ويا الإقليم', 21.36),
    ('s86.slogan', 'تكامل مو تداخل', 23.26),
    ('s86.sanad', 'مصطفى سند', 26.02),
    ('s86.sovereignty', 'السيادة الرقمية', 30.74),
    ('s86.beat1', 'تنظم الاتصالات والإعلام', 34.70),
    ('s86.overlap', 'وحدها، يزيد التداخل', 37.53),
    ('s87.sensitive', 'بيانات حساسة', 41.40),
    ('s87.streams', 'جغرافية', 42.68),
    ('s90.unified_app', 'وبيانات مواطنين', 43.63),
    ('s88.sectoral', 'ضوابط قطاعية', 46.68),
    ('s88.dec17', 'وبسبعطعش كانون', 50.52),
    ('s92b.committee', 'اللجنة العليا', 53.70),
    ('s92b.framework', 'لحوكمة البيانات', 59.23),
    ('s92b.beat1', 'هل قراراتها ملزمة للوزارات', 63.82),
    ('s91.no_law', 'لحماية البيانات الشخصية', 67.33),
    ('s92.no_regulator', 'جهة رقابة مختصة', 71.43),
    ('s92.no_date', 'ولا تاريخ', 72.98),
    ('s89.who_sees', 'فمنو يطلع على البيانات', 74.44),
    ('s89.leaked', 'إذا تسربت', 77.00),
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
        self.cue_sound("riser", gain_db=-21.5, label="ch11.riser_digital_sovereignty", at=self.cue_at("s86.sovereignty", 30.74))
        self.cue_sound("stinger", label="ch11.s86_digital_sovereignty", at=self.cue_at("s86.sovereignty", 30.74))
        self.cue_sound("hero_pop", label="ch11.s87_sensitive_data", at=self.cue_at("s87.sensitive", 41.40))
        self.cue_sound("tension_riser", gain_db=-21.0, label="ch11.rehook_unified_app", at=self.cue_at("s90.unified_app", 43.63))
        self.cue_sound("hero_pop", label="ch11.s90_unified_app", at=self.cue_at("s90.unified_app", 43.63))
        self.cue_sound("transition", label="ch11.s92b_data_governance", at=self.cue_at("s92b.framework", 59.23))
        self.cue_sound("sub_drop", gain_db=-20.5, label="ch11.rehook_no_privacy_law", at=self.cue_at("s91.no_law", 67.33))
        self.cue_sound("alert", label="ch11.s91_no_protection_law", at=self.cue_at("s91.no_law", 67.33))
        self.cue_sound("tension_swell", gain_db=-21.0, label="ch11.rehook_who_sees_data", at=self.cue_at("s89.who_sees", 74.44))
        self.cue_sound("stinger", label="ch11.s89_leak_accountability", at=self.cue_at("s89.leaked", 77.00))

    def construct(self):
        self.run_standard_chapter()
        self.camera_focus_push(**self.outro_focus_kwargs())


CH12_WORD_CUES = [
    ('s93.lead1', 'حجة المؤيدين', 0.34),
    ('s93.lead2', 'رأي خبير', 3.07),
    ('s93.necessity', 'ضرورة وطنية', 8.78),
    ('s93b.ahmed_kazem', 'وأحمد كاظم', 14.73),
    ('s93b.condition', 'صلاحيات واضحة', 19.52),
    ('s93b.beat1', 'النقل جانت', 24.35),
    ('s93b.beat2', 'ألفين وخمسة', 29.26),
    ('s94.no_budget', 'وبلا ميزانية مستقلة', 33.51),
    ('s95.no_minister', 'بلا وزير', 35.53),
    ('s96.dedicated', 'وزارة مخصصة', 38.06),
    ('s97.sig_law', 'قانون التوقيع الإلكتروني', 41.74),
    ('s97.thirteen_years', 'تلطعش سنة', 45.02),
    ('s98.instructions', 'تعليمات رقم واحد', 48.71),
    ('s98.beat1', 'وصدرت عن', 53.15),
    ('s99.market', 'بالسوق', 57.39),
    ('s100.competitor', 'نافس الوزير', 62.30),
    ('s101.draft', 'مشروع قانون الاقتصاد الرقمي', 66.26),
    ('s101.tail1', 'صلاحيات', 70.84),
    ('s101.tail_q', 'فايدة وزارة جديدة تبقى', 73.23),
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
        self.cue_sound("tension_swell", gain_db=-21.0, label="ch12.rehook_clear_powers", at=self.cue_at("s93b.condition", 19.52))
        self.cue_sound("riser", gain_db=-21.5, label="ch12.rehook_thirteen_years", at=self.cue_at("s97.thirteen_years", 45.02))
        self.cue_sound("counter_tick", label="ch12.s97_thirteen_years", at=self.cue_at("s97.thirteen_years", 45.02))
        self.cue_sound("transition", label="ch12.s98_instructions_2025", at=self.cue_at("s98.instructions", 48.71))
        self.cue_sound("hero_pop", label="ch12.s99_market_activation", at=self.cue_at("s99.market", 57.39))
        self.cue_sound("sub_drop", gain_db=-20.5, label="ch12.rehook_competitor_risk", at=self.cue_at("s100.competitor", 62.30))
        self.cue_sound("alert", label="ch12.s100_competitor_risk", at=self.cue_at("s100.competitor", 62.30))
        self.cue_sound("stinger", label="ch12.s101_unsettled_draft", at=self.cue_at("s101.draft", 66.26))

    def construct(self):
        self.run_standard_chapter()
        self.camera_focus_push(**self.outro_focus_kwargs(theta_deg=8.0))


CH13_WORD_CUES = [
    ('s102.gtmi', 'قبل الحكم', 0.00),
    ('s102.beat1', 'متوسط بسيط', 4.50),
    ('s102.beat2', 'العراق بمؤشر البنك الدولي', 9.15),
    ('s102.score', 'ستة وأربعين', 13.82),
    ('s102.beat3', 'والعراق منها', 19.95),
    ('s102.beat4', 'وبيانات منشورة عن', 21.03),
    ('s102b.core', 'بالأنظمة الأساسية', 27.11),
    ('s103.services', 'وبتقديم الخدمات', 29.20),
    ('s105.engagement', 'بمشاركة المواطنين', 33.38),
    ('s104.enablers', 'وبالممكنات', 39.70),
    ('s104.skills', 'والمهارات والابتكار', 43.75),
    ('s107.gap', 'الفجوة حوكمة', 48.44),
    ('s108.saudi', 'السعودية فوك تسعة وتسعين', 52.99),
    ('s108.jordan', 'والأردن فوك واحد وتسعين', 55.75),
    ('s106.rounded', 'أرقام المحاور مقرّبة', 58.89),
    ('s106.beat1', 'وسبعة وتسعين اقتصاداً', 63.28),
    ('s106.beat2', 'والمجموعة تصنيف أداء', 64.72),
    ('s109.jordan_model', 'والأردن غيّر اسم وزارة الاتصالات', 68.84),
    ('s109.beat1', 'وبقت سياسات الاتصالات', 74.91),
    ('s109.beat1b', 'وزارة ثانية', 78.36),
    ('s109.still_has', 'ومع هذا، عنده', 82.05),
    ('s109.beat2', 'مو نسخة طبق الأصل', 84.93),
    ('s109.lesson', 'جهة وحدة تقود', 89.64),
    ('s110.benchmark', 'المعيار اللي راح نقيس', 93.57),
    ('s110.tail1', 'مو هدف الإيرادات وحده', 96.42),
    ('s110.tail2', 'وقانون ما انحسم', 100.78),
    ('s110.tail_end', 'إنها تخلص', 102.87),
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
        self.cue_sound("sub_drop", gain_db=-20.5, label="ch13.rehook_governance_gap", at=self.cue_at("s107.gap", 48.44))
        self.cue_sound("alert", label="ch13.s107_governance_gap", at=self.cue_at("s107.gap", 48.44))
        self.cue_sound("counter_tick", label="ch13.s106_core_total_3d", at=self.cue_at("s106.rounded", 58.89))
        self.cue_sound("hero_pop", label="ch13.s108_saudi_jordan", at=self.cue_at("s108.saudi", 52.99))
        self.cue_sound("tension_riser", gain_db=-21.0, label="ch13.rehook_single_entity", at=self.cue_at("s109.lesson", 89.64))
        self.cue_sound("transition", label="ch13.s109_single_entity", at=self.cue_at("s109.lesson", 89.64))
        self.cue_sound("stinger", label="ch13.s110_benchmark", at=self.cue_at("s110.benchmark", 93.57))

    def construct(self):
        self.run_standard_chapter()
        self.camera_focus_push(**self.outro_focus_kwargs())


CH14_WORD_CUES = [
    ('s111.three_tests', 'بالاختبارات الثلاثة', 0.75),
    ('s111.docs', 'بالوثائق المنشورة', 4.12),
    ('s111.hanging', 'أو الوعود المعلّقة بلا', 7.62),
    ('s118.account', 'أولاً، الحساب', 12.30),
    ('s118.million_150', 'للمية وخمسين مليون دولار', 18.53),
    ('s118.audit', 'كشفاً مالياً مدققاً', 21.71),
    ('s118.beat1', 'دورة مالية سنوية كاملة', 26.47),
    ('s113.three_months', 'وعد الثلاثة أشهر', 31.69),
    ('s113.published_docs', 'ومسودة قانون الوزارة', 33.47),
    ('s112.feasibility', 'ودراسة الجدوى المنشورة', 39.73),
    ('s115.draft_law', 'يحسم الصلاحيات', 44.37),
    ('s116.protect', 'ويحمي البيانات والباحثين', 48.02),
    ('s116.beat1', 'وإذا انكتبت وما انشرت', 53.54),
    ('s117.transparency', 'الشفافية ما تحققت', 56.06),
    ('s117.hosted', 'تشرين الثاني، باستضافة لجنة', 58.66),
    ('s114.hundred_days', 'خطة مية يوم', 62.34),
    ('s114.committee', 'بمقدمة التشريعات اللازمة', 67.99),
    ('s117b.start_end', 'بدايتها ونهايتها', 70.30),
    ('s119.transaction', 'وثالثاً، المعاملة', 74.53),
    ('s120.comments', 'بالتعليقات', 77.98),
    ('s120.mobile', 'من الموبايل بلا ورق', 80.20),
    ('s122.verdict', 'الحكم بالنتائج', 84.35),
    ('s122.no_law', 'ولا كلفة معلنة', 89.42),
    ('s123.year_2015', 'بدمج ألفين وخمسطعش', 94.48),
    ('s123.risk', 'الخطر اليوم نفسه', 98.17),
    ('s121.return', 'وبالمتابعة', 101.97),
    ('s121.budget', 'والموازنة بنصها الرسمي', 103.02),
    ('s121.settlement', 'الدفع عليك', 108.44),
    ('s121.unit_cost', 'وكلفة التشكيلات من الموازنة', 111.26),
    ('s121.beat1', 'ثبتت تشكيلات ومناصب', 114.82),
    ('s121b.who_pays', 'منو يدفع', 119.20),
    ('s121b.who_benefits', 'منو يستفيد', 120.23),
    ('s121b.equation', 'تنقلب المعادلة', 124.65),
    ('s124.end_bridge', 'وبالفيديو الجاي', 128.89),
    ('s124.followup', 'كدامكم خطوة بخطوة', 133.68),
    ('s124.out', 'يرجّعك للورق', 137.39),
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
        self.cue_sound("riser", gain_db=-21.5, label="ch14.rehook_three_tests", at=self.cue_at("s111.three_tests", 0.75))
        self.cue_sound("hero_pop", label="ch14.s111_three_tests", at=self.cue_at("s111.three_tests", 0.75))
        self.cue_sound("tension_riser", gain_db=-21.0, label="ch14.rehook_transparency_gap", at=self.cue_at("s117.transparency", 56.06))
        self.cue_sound("alert", label="ch14.s117_transparency_gap", at=self.cue_at("s117.transparency", 56.06))
        self.cue_sound("counter_tick", label="ch14.s114_hundred_days", at=self.cue_at("s114.hundred_days", 62.34))
        self.cue_sound("sub_drop", gain_db=-20.5, label="ch14.rehook_results_verdict", at=self.cue_at("s122.verdict", 84.35))
        self.cue_sound("stinger", label="ch14.s122_results_verdict", at=self.cue_at("s122.verdict", 84.35))
        self.cue_sound("counter_tick", label="ch14.s123_year_2015_warning", at=self.cue_at("s123.year_2015", 94.48))
        self.cue_sound("tension_swell", gain_db=-21.0, label="ch14.rehook_who_pays_payoff", at=self.cue_at("s121b.who_pays", 119.20))
        self.cue_sound("hero_pop", label="ch14.s121b_who_pays_payoff", at=self.cue_at("s121b.who_pays", 119.20))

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
