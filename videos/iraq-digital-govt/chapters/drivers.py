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

    def outro_focus_kwargs(self, **overrides) -> dict[str, float | bool | str]:
        """Return kwargs for the chapter's closing `camera_focus_push()` call."""
        cfg: dict[str, float | bool | str] = {
            **self.OUTRO_FOCUS,
            "label": f"{self.chapter_id}.outro_focus",
        }
        cfg.update(overrides)
        # Outro runs after the final narration cue; ensure it executes instead of
        # returning budget_skipped (0.0s) when no subsequent narration cue exists.
        if "respect_cue_budget" not in cfg and "max_budget" not in cfg:
            target_dur = self.compensated_target_duration() if hasattr(self, "compensated_target_duration") else None
            if target_dur is not None:
                rem = max(0.0, (float(getattr(self, "t0", 0.0)) + float(target_dur)) - float(getattr(self, "now", 0.0)))
                if rem >= float(cfg.get("run_time", 0.60)):
                    cfg["max_budget"] = rem
                else:
                    cfg["respect_cue_budget"] = False
            else:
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
    ('s01.plate', 'معاملتك', 0.0),
    ('s04.unit', 'محور الاختبار', 0.3),
    ('s01.iraq_pass', 'عراق باس', 0.6),
    ('s01.q', 'السحابية', 1.2),
    ('s01.cloud', 'ولقاءاتها', 1.9),
    ('s01.google_cloud', 'كوكل كلاود', 2.4),
    ('s01.sub', 'تخلصك', 2.8),
    ('s01.loop', 'من', 4.0),
    ('s01.out', 'الورق', 5.0),
    ('s02.plate', 'لو', 5.6),
    ('s02.doc', 'رسوم', 6.8),
    ('s02.hero', 'يدعمها', 8.4),
    ('s02.out', 'وزيرها', 10.4),
    ('s03.plate', 'على', 11.0),
    ('s03.q', 'ترفع', 12.2),
    ('s03.lab', 'التوصيل', 13.6),
    ('s03.out', 'مناصب', 15.2),
    ('s04.plate', 'ما', 15.8),
    ('s04.hero', 'هيام', 17.0),
    ('s04.out', 'النفط', 20.0),
    ('s05.plate', 'مقياس', 20.6),
    ('s05.iraq.name', 'العراق', 21.8),
    ('s05.iraq.value', 'أقل من النصف', 23.2),
    ('s05.out', 'مية', 26.4),
    ('s06.plate', 'انولدت', 27.0),
    ('s06.clay', 'ألواح الطين', 28.2),
    ('s06.now', 'الدولة الرقمية', 29.8),
    ('s06.tag', 'بلا مصدر رسمي منشور', 30.8),
    ('s06.beat1', 'الدراجي كال', 31.25),
    ('s06.beat2', 'النفط بالمدخلات', 31.70),
    ('s06.beat3', 'حسب بيان', 32.15),
    ('s06.beat4', 'وبلا رقم', 32.60),
    ('s06.beat5', 'نبدي بالاختبار', 33.05),
    ('s06.out', 'الحكم', 33.50),
    ('s07.plate', 'البرلمان', 34.1),
    ('s07.keep', 'الاقتصاد الرقمي والحوكمة', 35.3),
    ('s07.drop1', 'والعلوم', 37.1),
    ('s07.drop2', 'والتكنولوجيا', 38.5),
    ('s07.beat1', 'ثانية لهويتها', 39.3),
    ('s07.q', 'بلا', 40.1),
    ('s07.beat2', 'مو زينة', 40.92),
    ('s07.out', 'ما', 41.7),
    ('s08.beat1', 'بسحابة وطنية', 42.15),
    ('s08.plate', 'المواطن', 42.6),
    ('s08.citizen', 'الرئيسية', 43.8),
    ('s08.path', 'مو', 45.2),
    ('s08.door', 'هي', 48.0),
    ('s08.out', 'ويا', 49.8),
]


class Chapter01(ChapterDriver):
    opening_mode = True
    chapter_id = "ch01"
    asr_file = "cues-ch01-asr.json"
    word_cues = CH01_WORD_CUES
    CAMERA_FOCUS_PUSHES = {
        "S02NoLaw": focus(16.0, -10.0, 1.07, 0.65),
        "S05Gtmi": focus(20.0, 12.0, 1.08, 0.70),
        "S08FourGoals": focus(18.0, -12.0, 1.07, 0.65),
    }
    SHOTS = (
        _s01.S01Hook, _s01.S02NoLaw, _s01.S03ExpansionCost, _s01.S04SecondAfterOil,
        _s01.S05Gtmi, _s01.S06Title, _s01.S07NameShrink, _s01.S08FourGoals,
    )
    RETENTION_BEATS = (
        ("s01.loop", "ch01.rehook_opening_loop", "opening_hook"),
    )

    def cue_chapter_sfx(self):
        self.cue_sound("tension_riser", gain_db=-21.0, label="ch01.tension_opening_loop", at=self.cue_at("s01.loop", 4.0))
        self.cue_sound("stinger", label="ch01.rehook_opening_loop", at=self.cue_at("s01.loop", 4.0))
        self.cue_sound("sub_drop", gain_db=-20.5, label="ch01.sub_drop_no_law_590", at=self.cue_at("s02.hero", 8.4))
        self.cue_sound("alert", label="ch01.s02_no_law_590", at=self.cue_at("s02.hero", 8.4))
        self.cue_sound("hero_pop", label="ch01.s04_money_at_stake", at=self.cue_at("s04.hero", 17.0))
        self.cue_sound("counter_tick", label="ch01.s05_gtmi_score", at=self.cue_at("s05.iraq.value", 23.2))
        self.cue_sound("tension_swell", gain_db=-21.0, label="ch01.tension_name_shrink", at=self.cue_at("s07.drop1", 35.4))
        self.cue_sound("stinger", label="ch01.s07_name_shrink", at=self.cue_at("s07.drop1", 35.4))
        self.cue_sound("transition", label="ch01.s08_four_goals_exit", at=self.cue_at("s08.door", 46.0))

    def construct(self):
        self.run_standard_chapter()
        self.camera_focus_push(**self.outro_focus_kwargs(zoom=1.05, phi_deg=12.0, theta_deg=-8.0))


CH02_WORD_CUES = [
    ('S09:الاستعداد', 'الاستعداد', 0.0),
    ('S09:لإطلاقه', 'لإطلاقه', 1.4),
    ('S09:خدمات', 'خدمات', 2.9),
    ('S10:وقبله', 'وقبله', 5.2),
    ('S10:بوابة', 'بوابة', 6.6),
    ('S12:نيسان', 'بنيسان', 9.0),
    ('S12:ألف', 'لألف', 10.4),
    ('S12:خدماتها', 'وخمسين', 11.8),
    ('S12:اليوم', 'اليوم', 13.2),
    ('S11:إلكترونية', 'إلكترونية', 15.6),
    ('S11:ورقية', 'والمركز', 17.2),
    ('S13:الاسم', 'ألفين', 20.0),
    ('S13:نفسه', 'نفسه', 21.3),
    ('S13:انستعمل', 'هالنقل', 22.6),
    ('S13:كورونا', 'يحتاج', 24.0),
    ('S13:شهاداتها', 'إعلان', 25.4),
    ('S14:فالاختبار', 'فالاختبار', 28.0),
    ('S14:عراق', 'عراق', 29.2),
    ('S14:يوحّد', 'يوحّد', 30.5),
    ('S14:لو', 'لو', 31.8),
    ('S14:يكررها', 'يكررها', 33.0),
    ('rehook.ch02_zero_cash', 'بس السؤال الأهم بعده جاي', 34.4),
    ('S14:beat1', 'وأغلب الفلوس', 35.09),
    ('S15:الهدف', 'الهدف', 35.8),
    ('S15:صفر', 'صفر', 37.0),
    ('S15:نقد', 'نقد', 38.2),
    ('S15:بالحرف', 'إصدار', 39.6),
    ('S15:تقليل', 'المركزي', 41.0),
    ('S16:تقني', 'تقني', 43.6),
    ('S16:الدينار', 'الدينار', 45.0),
    ('S16:الإلكتروني', 'الإلكتروني', 46.4),
    ('S16:البنك', 'إصدار', 47.8),
    ('S16:المركزي', 'مو', 49.2),
    ('S17:أيلول', 'أيلول', 52.0),
    ('S17:حوالي', 'حوالي', 53.3),
    ('S17:أربعة', 'أربعة', 54.6),
    ('S17:وتسعين', 'وتسعين', 55.9),
    ('S17:العملة', 'العملة', 57.2),
    ('S17:المصدرة', 'المصدرة', 58.6),
    ('S17:التداول', 'التداول', 60.0),
    ('S17:tail1', 'جبير للتعامل', 60.8),
]


class Chapter02(ChapterDriver):
    chapter_id = "ch02"
    asr_file = "cues-ch02_04-asr.json"
    word_cues = CH02_WORD_CUES
    CAMERA_FOCUS_PUSHES = {
        "S12Total1048": focus(18.0, -12.0, 1.07, 0.65),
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
        self.cue_sound("hero_pop", label="ch02.s09_iraq_pass", at=self.cue_at("S09:الاستعداد", 0.0))
        self.cue_sound("counter_tick", label="ch02.s12_total_1048", at=self.cue_at("S12:ألف", 10.4))
        self.cue_sound("alert", label="ch02.s14_unify_or_repeat", at=self.cue_at("S14:يوحّد", 30.5))
        self.cue_sound("tension_riser", gain_db=-21.0, label="ch02.riser_zero_cash", at=self.cue_at("rehook.ch02_zero_cash", 34.4))
        self.cue_sound("stinger", label="ch02.rehook_zero_cash", at=self.cue_at("rehook.ch02_zero_cash", 34.4))
        self.cue_sound("stinger", label="ch02.s15_zero_cash", at=self.cue_at("S15:صفر", 37.0))
        self.cue_sound("sub_drop", gain_db=-20.5, label="ch02.sub_drop_cash_94", at=self.cue_at("S17:وتسعين", 55.9))
        self.cue_sound("counter_tick", label="ch02.s17_cash_94", at=self.cue_at("S17:وتسعين", 55.9))

    def construct(self):
        self.run_standard_chapter()
        self.camera_focus_push(**self.outro_focus_kwargs())


CH03_WORD_CUES = [
    ('S18:توطين', 'توطين', 0.0),
    ('S18:البيانات', 'البيانات', 1.2),
    ('S18:داخل', 'داخل', 2.5),
    ('S18:البلد', 'البلد', 3.8),
    ('S18:سحابة', 'إرم', 5.2),
    ('S18:حماية', 'الرقمي', 6.4),
    ('S19:انفتح', 'وبثلاثة', 7.8),
    ('S19:وعشرين', 'وعشرين', 9.2),
    ('S19:مذكرة', 'اجتمع', 10.8),
    ('S19:وطنية', 'الوزير', 12.2),
    ('rehook.ch03_google_reality', 'ويا', 13.6),
    ('S19b:اجتمع', 'مدير', 15.0),
    ('S19b:كوكل', 'كوكل', 16.4),
    ('S19b:Commercis', 'Commercis', 17.8),
    ('S19b:مذكرة', 'مذكرة', 19.2),
    ('S19b:beat1', 'والطلب وحده', 19.93),
    ('S19b:وقّعت', 'وقّعت', 20.6),
    ('S19b:beat2', 'ومركز بيانات', 21.33),
    ('S19b:استعداد', 'استعدادها', 22.0),
    ('S19b:مشتغل', 'مشتغل', 23.4),
    ('S19b:ملزماً', 'ملزماً', 24.8),
    ('S20:تكملون', 'تكملون', 27.6),
    ('S20:الموجود', 'الموجود', 29.0),
    ('S20:خط ثاني بصفّه؟', 'خط ثاني بصفّه؟', 30.6),
    ('S20:يملك', 'يملك', 32.4),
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
        self.cue_sound("hero_pop", label="ch03.s18_data_localization", at=self.cue_at("S18:توطين", 0.0))
        self.cue_sound("transition", label="ch03.s19_national_cloud", at=self.cue_at("S19:مذكرة", 10.8))
        self.cue_sound("tension_riser", gain_db=-21.0, label="ch03.riser_google_reality", at=self.cue_at("rehook.ch03_google_reality", 13.6))
        self.cue_sound("stinger", label="ch03.rehook_google_reality", at=self.cue_at("rehook.ch03_google_reality", 13.6))
        self.cue_sound("tension_swell", gain_db=-21.0, label="ch03.tension_nonbinding_mou", at=self.cue_at("S19b:ملزماً", 24.8))
        self.cue_sound("alert", label="ch03.s19b_nonbinding_mou", at=self.cue_at("S19b:ملزماً", 24.8))
        self.cue_sound("riser", gain_db=-21.5, label="ch03.riser_ownership_question", at=self.cue_at("S20:يملك", 32.4))
        self.cue_sound("stinger", label="ch03.s20_ownership_question", at=self.cue_at("S20:يملك", 32.4))

    def construct(self):
        self.run_standard_chapter()
        self.camera_focus_push(**self.outro_focus_kwargs(theta_deg=8.0))


CH04_WORD_CUES = [
    ('S21:lead1', 'الهدف الرابع', 0.0),
    ('S21:lead2', 'تشرين الأول', 0.45),
    ('S21:أربعة', 'أربعة', 0.9),
    ('S21:خمسة', 'خمسة', 1.8),
    ('S21:beat1', 'الرقم بوكالة', 2.7),
    ('S21:وستمية', 'وستمية', 3.6),
    ('S21b:الأرجح', 'الأرجح', 6.2),
    ('S21b:بالدينار', 'بالدينار', 7.6),
    ('S21b:ألف', 'ألف', 9.0),
    ('S21b:يساوي', 'يساوي', 10.4),
    ('S21b:ثلاثة', 'ثلاثة', 11.8),
    ('S21b:beat1', 'بعدين خمسة', 12.48),
    ('S21b:beat2', 'الأول بلا', 13.16),
    ('S21b:beat3', 'ثبّتوا العملة', 13.83),
    ('S22:عملياتها', 'عملياتها', 14.5),
    ('S22:مراكز', 'مراكز', 15.9),
    ('S22:خارج', 'خارج', 17.2),
    ('S22:البلاد', 'البلاد', 18.5),
    ('S22:التحصيل', 'التحصيل', 19.9),
    ('S24:إعلانات', 'إعلانات', 22.8),
    ('S24:ميديا', 'ميديا', 24.1),
    ('S24:beat1', 'توك ويوتيوب', 24.77),
    ('S24:بلا', 'بلا', 25.4),
    ('S24:مكاتب', 'مكاتب', 26.8),
    ('S24:لبرّا', 'لبرّا', 28.2),
    ('S24:beat2', 'لو نشاط', 28.91),
    ('rehook.ch04_math_twist', 'وهنا تنفتح المفاجأة اللي تغيّر كل الحساب', 29.6),
    ('S24:beat3', 'رقم معلن', 30.05),
    ('S24:beat4', 'وبعدها نشوف', 30.50),
    ('S24:beat5', 'نختبر أضيق', 30.95),
    ('S28:خمسة', 'خمسة', 31.4),
    ('S28:مو', 'مو', 32.8),
    ('S28:أرباح', 'أرباح', 34.2),
    ('S28:صافي', 'وحدة', 35.6),
    ('S29:خمسة', 'بإيرادات', 38.4),
    ('S29:هامش', 'هامش', 39.8),
    ('S29:ضريبة', 'قاعدة', 41.2),
    ('S29:الناتج', 'الناتج', 42.6),
    ('S29:مليون', 'مليون', 44.0),
    ('S29:عشرين', 'عشرين', 45.6),
    ('S29b:المستحيل', 'المستحيل', 48.4),
    ('S29b:ثمانمية', 'ثمانمية', 50.0),
    ('S29b:beat1', 'مو توقع', 50.53),
    ('S29b:beat2', 'على نسبة', 51.07),
    ('S29b:أقل', 'أقل', 51.6),
]


class Chapter04(ChapterDriver):
    chapter_id = "ch04"
    asr_file = "cues-ch02_04-asr.json"
    word_cues = CH04_WORD_CUES
    CAMERA_FOCUS_PUSHES = {
        "S21bDinarConversion": focus(18.0, -12.0, 1.07, 0.65),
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
        self.cue_sound("counter_tick", label="ch04.s21_trade_jump", at=self.cue_at("S21:وستمية", 3.6))
        self.cue_sound("hero_pop", label="ch04.s21b_dinar_conversion", at=self.cue_at("S21b:يساوي", 10.4))
        self.cue_sound("alert", label="ch04.s22_outside_tax", at=self.cue_at("S22:التحصيل", 19.9))
        self.cue_sound("tension_riser", gain_db=-21.0, label="ch04.riser_math_twist", at=self.cue_at("rehook.ch04_math_twist", 29.6))
        self.cue_sound("stinger", label="ch04.rehook_math_twist", at=self.cue_at("rehook.ch04_math_twist", 29.6))
        self.cue_sound("counter_tick", label="ch04.s29_tax_math", at=self.cue_at("S29:الناتج", 42.2))
        self.cue_sound("sub_drop", gain_db=-20.5, label="ch04.sub_drop_impossible_840", at=self.cue_at("S29b:المستحيل", 48.0))
        self.cue_sound("stinger", label="ch04.s29b_impossible_840", at=self.cue_at("S29b:المستحيل", 48.0))

    def construct(self):
        self.run_standard_chapter()
        self.camera_focus_push(**self.outro_focus_kwargs())


CH05_WORD_CUES = [
    ('s32.ring', 'قارنوا', 0.0),
    ('s32.arc', 'غطى', 1.15),
    ('s32.centre', 'ثمانية', 2.3),
    ('s32.drop', 'الإيرادات', 3.45),
    ('s32.other_arc', 'وغير', 4.6),
    ('s32.leader', 'النفطية', 5.75),
    ('s32.other', 'خمسطعش', 6.9),
    ('s31.sheet', 'وبسعر', 9.0),
    ('s31.label', 'للمصارف', 10.15),
    ('s31.hero', 'ألف', 11.3),
    ('s31.unit', 'للدولار', 12.45),
    ('s33.year', 'غير', 14.5),
    ('s33.hero', 'أحدعش', 15.65),
    ('s33.approx', 'مليار', 16.8),
    ('s33.customs', 'المستحيل', 17.95),
    ('s33.beat1', 'النفط', 19.28),
    ('s33b.day', 'ميتين', 20.5),
    ('s33b.tax', 'فالأربعة', 22.75),
    ('s33b.beat1', 'أقل من', 23.88),
    ('s33b.half', 'نص', 25.0),
    ('rehook.ch05_customs_reality', 'بالمية', 26.5),
    ('s34.cables', 'والكمارك', 28.0),
    ('s34.box', 'وحدها', 29.15),
    ('s34.hero', 'وتريليونين', 30.3),
    ('s34.approx', 'أكثر', 31.45),
    ('s34.quay_gold', 'فإذا', 32.6),
    ('s34.quay_rest', 'المقصود', 33.75),
    ('s34.beat1', 'يتجاوز الكمارك', 34.72),
    ('s34.beat2', 'مفيد', 35.63),
    ('s34.threshold', 'الكمارك', 36.6),
    ('S23:فرض', 'فرض', 39.5),
    ('S23:ضرائب', 'ضرائب', 40.8),
    ('S23:رسوم', 'رسوم', 42.1),
    ('S23:بقانون', 'بقانون', 43.4),
    ('S25:انفرض', 'انفرض', 45.5),
    ('S25:طلب', 'طلب', 46.8),
    ('S25:تنتقل', 'تنتقل', 48.1),
    ('S25:المواطن', 'المواطن', 49.4),
    ('S26:بائع', 'بائع', 51.5),
    ('S26:ياخذ', 'ياخذ', 52.8),
    ('S26:دفع', 'دفع', 54.1),
    ('S26:الاستلام', 'الاستلام', 55.4),
    ('S26:beat1', 'عن الوزير', 56.08),
    ('S26:beat2', 'وبعشرة كانون', 56.82),
    ('S27:مية', 'مية', 57.5),
    ('S27:وخمسين', 'وخمسين', 58.8),
    ('S27:مليون', 'مليون', 60.1),
    ('S27:beat1', 'وحدة', 60.74),
    ('S27:توفير', 'توفير', 61.4),
    ('s35.title', 'نقارن', 63.5),
    ('s35.saving', 'التوفير', 64.65),
    ('s35.tax', 'وضريبة', 65.8),
    ('s35.baseline', 'بعيد', 66.95),
    ('s35.tower', 'كمارك', 68.1),
    ('s35.tower_lab', 'فوك', 69.25),
    ('s35.beat1', 'تنحسب', 69.70),
    ('cta.midroll_subscribe', 'فاشتركوا من هسه حتى توصلكم المقارنة', 70.15),
    ('s36.promise', 'خلصنا', 70.95),
    ('s36.useful', 'ممكن', 72.10),
    ('s36.second', 'للثانية', 73.25),
    ('s36.narrow', 'بالتعريف', 74.40),
]


class Chapter05(ChapterDriver):
    chapter_id = "ch05"
    asr_file = "cues-ch05_07-asr.json"
    word_cues = CH05_WORD_CUES
    CAMERA_FOCUS_PUSHES = {
        "S32OilShare": focus(18.0, -12.0, 1.07, 0.65),
        "S33bHalfOilDay": focus(18.0, 10.0, 1.07, 0.65),
        "S34CustomsAlone": focus(20.0, 12.0, 1.08, 0.70),
        "S26MarketReality": focus(16.0, -10.0, 1.07, 0.65),
        "S35FarFromSecond": focus(22.0, -14.0, 1.09, 0.70),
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
        self.cue_sound("hero_pop", label="ch05.s32_oil_share_88", at=self.cue_at("s32.centre", 2.30))
        self.cue_sound("counter_tick", label="ch05.s31_exchange_rate", at=self.cue_at("s31.hero", 11.30))
        self.cue_sound("sub_drop", gain_db=-20.5, label="ch05.sub_drop_half_oil_day", at=self.cue_at("s33b.half", 25.00))
        self.cue_sound("alert", label="ch05.s33b_half_oil_day", at=self.cue_at("s33b.half", 25.00))
        self.cue_sound("tension_riser", gain_db=-21.0, label="ch05.riser_customs_reality", at=self.cue_at("rehook.ch05_customs_reality", 26.50))
        self.cue_sound("stinger", label="ch05.rehook_customs_reality", at=self.cue_at("rehook.ch05_customs_reality", 26.50))
        self.cue_sound("tension_swell", gain_db=-21.0, label="ch05.tension_tax_by_law", at=self.cue_at("S23:بقانون", 43.40))
        self.cue_sound("alert", label="ch05.s23_tax_by_law", at=self.cue_at("S23:بقانون", 43.40))
        self.cue_sound("riser", gain_db=-21.5, label="ch05.riser_customs_tower", at=self.cue_at("s35.tower", 68.10))
        self.cue_sound("stinger", label="ch05.s35_customs_tower", at=self.cue_at("s35.tower", 68.10))
        self.cue_sound("hero_pop", label="ch05.cta_midroll_subscribe", at=self.cue_at("cta.midroll_subscribe", 70.00))

    def construct(self):
        self.run_standard_chapter()
        self.camera_focus_push(**self.outro_focus_kwargs())


CH06_WORD_CUES = [
    ('s37.lead1', 'الاختبار الثاني', 0.0),
    ('s37.lead2', 'يمس معاملتك', 0.25),
    ('s37.lead3', 'قرار نيابي', 0.50),
    ('s37.road', 'أول', 0.7),
    ('s37.beat1', 'قانون', 1.15),
    ('s37.beat2', 'من الدستور', 1.60),
    ('s37.beat3', 'وما حسم', 2.05),
    ('s37.beat4', 'وعد من', 2.50),
    ('s37.beat5', 'بداية مهلته', 2.95),
    ('s37.beat6', 'ثبت الوعد', 3.40),
    ('s37.beat7', 'بمنتدى الاقتصاد', 3.85),
    ('s37.apr', 'سنة', 4.30),
    ('s37.sep', 'شهر', 5.45),
    ('s37.jun', 'كال', 6.60),
    ('s37.oct', 'عام', 7.75),
    ('s38.adviser', 'الدراسة', 11.30),
    ('s38.idea', 'فكرة', 12.45),
    ('s38.overlap', 'بس', 13.60),
    ('s38.badge', 'ما', 14.75),
    ('s39.feasibility', 'بحزيران', 18.30),
    ('s39.beat1', 'البدايات المنقولة', 18.86),
    ('s39.hero', 'مية', 19.45),
    ('s39.reported', 'بلا', 20.60),
    ('s39.two', 'وثيقتين', 21.75),
    ('s39.verify', 'التحقق', 24.65),
    ('s40.darraji', 'الدراجي', 27.60),
    ('s40.right_words', 'يكول', 28.75),
    ('s40.beat1', 'هاي الحكومة', 29.89),
    ('s40.left_words', 'الحقيبة', 31.05),
    ('s40.vs', 'قوله', 32.20),
    ('s41.thread_r', 'والروايتان', 35.75),
    ('s41.right', 'تحضير', 36.90),
    ('s41.thread_l', 'هاي', 38.05),
    ('s41.left', 'الحقيبة', 39.20),
    ('s41.knot', 'القيادية', 40.35),
    ('s41.verdict', 'مشروع', 41.50),
    ('rehook.ch06_budget_stakes', 'ورواية', 43.25),
    ('s42.rows', 'التخصيص', 45.05),
    ('s42.hands', 'ما', 46.20),
    ('s42.box', 'تنفي', 47.35),
    ('s42.ballot', 'الدراسة', 48.50),
    ('s42.check', 'تفرض', 49.65),
    ('s42.vote', 'نشرها', 50.80),
    ('s42.minister', 'سؤال', 51.95),
    ('s43.crane', 'الكلفة', 55.50),
    ('s43.masters', 'قبل', 56.65),
    ('s43.reconstruction', 'لا', 57.80),
    ('s43.industry', 'على', 58.95),
    ('s43.name', 'ولادة', 60.10),
    ('s44.belt', 'أكو', 63.65),
    ('s44.military', 'سؤال', 64.80),
    ('s44.adviser', 'يمس', 65.95),
    ('s44.beat1', 'ومنو يقودها', 66.40),
    ('s44.beat2', 'للصناعة من', 66.85),
    ('s44.beat3', 'من ألفين', 67.30),
    ('s44.beat4', 'وواحد وعشرين', 67.75),
    ('s44.beat5', 'بمخالفة القرار', 68.20),
    ('s44.beat6', 'ساوث', 68.65),
    ('s44.beat7', 'والبوابات الذكية', 69.10),
    ('s44.beat8', 'وعشرين لأيلول', 69.55),
    ('s44.beat9', 'تصريحات تشرين', 70.00),
    ('s44.beat10', 'أيلول ألفين', 70.45),
    ('s44.digital', 'الموازنة', 70.95),
    ('s44.tail1', 'الفني اللي', 71.75),
]


class Chapter06(ChapterDriver):
    chapter_id = "ch06"
    asr_file = "cues-ch05_07-asr.json"
    word_cues = CH06_WORD_CUES
    CAMERA_FOCUS_PUSHES = {
        "S37Timeline": focus(16.0, -10.0, 1.06, 0.65),
        "S39Study133": focus(18.0, -12.0, 1.07, 0.65),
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
        self.cue_sound("transition", label="ch06.s37_origin_timeline", at=self.cue_at("s37.road", 0.70))
        self.cue_sound("counter_tick", label="ch06.s39_study_133_pages", at=self.cue_at("s39.hero", 17.00))
        self.cue_sound("tension_swell", gain_db=-21.0, label="ch06.tension_two_stories", at=self.cue_at("s40.vs", 29.75))
        self.cue_sound("alert", label="ch06.s40_two_stories", at=self.cue_at("s40.vs", 29.75))
        self.cue_sound("riser", gain_db=-21.5, label="ch06.riser_budget_stakes", at=self.cue_at("rehook.ch06_budget_stakes", 40.80))
        self.cue_sound("stinger", label="ch06.rehook_budget_stakes", at=self.cue_at("rehook.ch06_budget_stakes", 40.80))
        self.cue_sound("hero_pop", label="ch06.s42_parliament_vote", at=self.cue_at("s42.check", 47.20))
        self.cue_sound("sub_drop", gain_db=-20.5, label="ch06.sub_drop_cv_verdict", at=self.cue_at("s44.digital", 64.65))
        self.cue_sound("stinger", label="ch06.s44_cv_verdict", at=self.cue_at("s44.digital", 64.65))

    def construct(self):
        self.run_standard_chapter()
        self.camera_focus_push(**self.outro_focus_kwargs(theta_deg=8.0))


CH07_WORD_CUES = [
    ('s45.question', 'أعلنت', 0.7),
    ('s45.huquq', 'حقوق', 1.85),
    ('s45.ishraqa', 'وإشراقة', 3.0),
    ('s45.abshir', 'وأبشر', 4.15),
    ('s45.badr', 'بدر', 5.3),
    ('s45.independents', 'ومستقلين', 6.45),
    ('s46.table', 'اعتراض', 10.0),
    ('s46.hero', 'على', 12.65),
    ('s46.reasons', 'الحكومة', 13.8),
    ('s46.beat1', 'وحدة شاغرة', 15.07),
    ('s46.beat2', 'توسّع إداري', 16.23),
    ('s47.seats', 'حضر', 17.5),
    ('s47.present', 'ميتين', 18.65),
    ('s47.total', 'تلثمية', 19.8),
    ('s47.absent', 'ثمانية', 20.95),
    ('s48.declared', 'ثمنطعش', 24.0),
    ('s48.beat1', 'كانون', 24.54),
    ('s48.q', 'فما', 25.15),
    ('s48.absent', 'الغايبين', 26.3),
    ('s49.door', 'لباب', 29.85),
    ('s49.door_lab', 'محاصصة', 31.0),
    ('s49.posts', 'درجات', 33.3),
    ('s49.wanted', 'تقلل', 34.45),
    ('s50.who', 'وتضبط', 38.0),
    ('s50.trunk', 'وحذّرت', 39.15),
    ('s50.beat1', 'بسبعة', 39.60),
    ('s50.beat2', 'مباشرة بالصلاحيات', 40.05),
    ('s50.branches', 'الهيكل', 40.50),
    ('s50.dept', 'الجديد', 41.65),
    ('s50.leaves', 'يولّد', 42.80),
    ('s50.section', 'خمسة', 43.95),
    ('s51.departments', 'على', 47.50),
    ('s51.dozens', 'وعشرات', 48.65),
    ('s51.over75', 'وبعض', 49.80),
    ('s51.unit', 'وسبعين', 50.95),
    ('s51.transcript', 'المؤتمر', 53.85),
    ('s52.question', 'واستشهدت', 56.80),
    ('s52.cited', 'تسعمية', 57.95),
    ('s52.circulated', 'خمسمية', 59.10),
    ('s52.beat1', 'وما نكدر', 59.66),
    ('s52.clash', 'جديدة', 60.25),
    ('s52.beat2', 'بندوة المهندسين', 60.82),
    ('s52b.start300', 'تلثمية', 61.40),
    ('s52b.to600', 'ستمية', 62.55),
    ('s52b.question', 'تشمل', 63.70),
    ('s52b.staff4000', 'أربعة', 64.85),
    ('s53.building', 'نرجع', 68.40),
    ('s53.roof', 'الوزارة', 69.55),
    ('s53.crane', 'يهم', 70.70),
    ('s53.late', 'منين', 71.85),
    ('s53.beat1', 'وهنا تدخل', 72.30),
    ('rehook.ch07_pocket_tax', 'الوزارة', 72.75),
    ('s53e.discussed', 'بخمسطعش', 73.35),
    ('s53e.statement', 'بيان', 74.50),
    ('s53e.reports', 'تقارير', 75.65),
    ('s53e.two', 'روايتان', 76.80),
    ('s53e.update', 'تأجل', 77.95),
    ('s53e.beat1', 'وعشرين', 78.50),
    ('s53b.draft', 'ما', 79.10),
    ('s53b.beat1', 'الخبير الاقتصادي', 79.67),
    ('s53b.ten', 'عشرة', 80.25),
    ('s53b.scope', 'الهاتف', 81.40),
    ('s53b.description', 'وصفها', 82.55),
    ('s53b.draft_note', 'الرسمي', 83.70),
    ('s53f.attrib', 'المرسومي', 87.25),
    ('s53f.fees', 'رسوم', 88.40),
    ('s53f.creators', 'وصناع', 89.55),
    ('s53f.norate', 'بلا', 90.70),
    ('s53c.article', 'تسعطعش', 94.25),
    ('s53c.attrib', 'استعراضه', 94.80),
    ('s53c.who', 'الوزراء', 95.40),
    ('s53c.retain', 'والاحتفاظ', 96.55),
    ('s53c.eighty', 'بثمانين', 97.70),
    ('s53c.includes', 'تشمل', 98.85),
    ('s53c.beat1', 'إلا بقانون', 100.00),
    ('s53c.beat2', 'حصتها منها', 101.25),
    ('s53d.twenty', 'عشرين', 102.40),
    ('s53d.cancelled', 'بالحقيقة', 103.55),
    ('s53d.ten', 'العشرة', 104.70),
    ('s53d.basis', 'أساس', 105.85),
    ('s53d.tail1', 'يحتاج نص', 106.65),
    ('s53d.tail2', 'بديل أخف', 107.45),
    ('s53d.tail3', 'الفلوس وحدها', 108.60),
]


class Chapter07(ChapterDriver):
    chapter_id = "ch07"
    asr_file = "cues-ch05_07-asr.json"
    word_cues = CH07_WORD_CUES
    CAMERA_FOCUS_PUSHES = {
        "S47Attendance261": focus(18.0, -12.0, 1.07, 0.65),
        "S50YasiriWarning": focus(20.0, 12.0, 1.08, 0.70),
        "S52Number950vs590": focus(18.0, -12.0, 1.08, 0.65),
        "S53PostsBeforeBudget": focus(18.0, -14.0, 1.07, 0.65),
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
        ("rehook.ch07_pocket_tax", "ch07.rehook_pocket_tax", "trough_turn_2"),
    )

    def cue_chapter_sfx(self):
        self.cue_sound("hero_pop", label="ch07.s45_boycott_blocs", at=self.cue_at("s45.question", 0.70))
        self.cue_sound("counter_tick", label="ch07.s47_attendance_261", at=self.cue_at("s47.present", 18.65))
        self.cue_sound("tension_swell", gain_db=-21.0, label="ch07.tension_yasiri_warning", at=self.cue_at("s50.trunk", 39.15))
        self.cue_sound("alert", label="ch07.s50_yasiri_warning", at=self.cue_at("s50.trunk", 39.15))
        self.cue_sound("counter_tick", label="ch07.s52_number_clash", at=self.cue_at("s52.cited", 57.75))
        self.cue_sound("tension_riser", gain_db=-21.0, label="ch07.riser_pocket_tax", at=self.cue_at("rehook.ch07_pocket_tax", 72.20))
        self.cue_sound("stinger", label="ch07.rehook_pocket_tax", at=self.cue_at("rehook.ch07_pocket_tax", 72.20))
        self.cue_sound("sub_drop", gain_db=-20.5, label="ch07.sub_drop_article19_retain80", at=self.cue_at("s53c.eighty", 97.15))
        self.cue_sound("alert", label="ch07.s53c_article19_retain80", at=self.cue_at("s53c.eighty", 97.15))
        self.cue_sound("stinger", label="ch07.s53d_tax_20_vs_10", at=self.cue_at("s53d.cancelled", 103.00))

    def construct(self):
        self.run_standard_chapter()
        self.camera_focus_push(**self.outro_focus_kwargs())


CH08_WORD_CUES = [
    ('s54.lead1', 'انتقل إلها', 0.0),
    ('s54.from_zero', 'الصفر', 0.9),
    ('s54.five_entities', 'خمس جهات', 1.8),
    ('s54.beat1', 'الذكاء الاصطناعي', 2.5),
    ('s54.beat2', 'والخامسة هيئة', 3.16),
    ('s54.beat3', 'ويا كل', 3.8),
    ('s55.seven_fields', 'سبع دوائر', 4.5),
    ('s55.work_fields', 'مجالات عمل', 6.2),
    ('s55.beat1', 'وملاك وميزانية', 7.09),
    ('s55.three_groups', 'والحوكمة', 8.0),
    ('s55.beat2', 'والكتاب المنقول', 8.77),
    ('rehook.ch08_turning_point', 'وهنا نوصل لأكبر نقطة تحوّل بالقصة كلها', 9.6),
    ('s55.beat3', 'البحث العلمي', 10.12),
    ('s55.beat4', 'ملاك منشور', 10.66),
    ('s56.company', 'الشركة العامة', 11.2),
    ('s56.industry', 'شنو', 13.0),
    ('s57.staff', 'تنتقل', 16.0),
    ('s57.assets', 'وأصولها', 17.8),
    ('s59.pm_office', 'الأول', 20.8),
    ('s59.nsa', 'لتجهيز', 22.8),
    ('s60.transferred', 'نقل', 25.6),
    ('s61.one_roof', 'بسقف واحد', 28.4),
    ('s62.disappeared', 'إذا', 31.2),
    ('s62.science_tech', 'واضحة', 32.8),
    ('s65.not_cosmetic', 'إذا', 35.8),
    ('s65.link', 'جهة', 37.6),
    ('s65.beat1', 'العلوم هو', 39.2),
    ('s65.beat2', 'وهنا أزمة', 41.0),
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
        self.cue_sound("hero_pop", label="ch08.s54_five_entities", at=self.cue_at("s54.five_entities", 1.8))
        self.cue_sound("counter_tick", label="ch08.s55_seven_fields", at=self.cue_at("s55.seven_fields", 4.5))
        self.cue_sound("riser", gain_db=-21.5, label="ch08.riser_turning_point", at=self.cue_at("rehook.ch08_turning_point", 9.6))
        self.cue_sound("stinger", label="ch08.rehook_turning_point", at=self.cue_at("rehook.ch08_turning_point", 9.6))
        self.cue_sound("transition", label="ch08.s56_general_company", at=self.cue_at("s56.company", 11.2))
        self.cue_sound("sub_drop", gain_db=-20.5, label="ch08.sub_drop_science_disappeared", at=self.cue_at("s62.disappeared", 31.2))
        self.cue_sound("alert", label="ch08.s62_science_disappeared", at=self.cue_at("s62.disappeared", 31.2))
        self.cue_sound("stinger", label="ch08.s65_not_cosmetic", at=self.cue_at("s65.not_cosmetic", 35.8))

    def construct(self):
        self.run_standard_chapter()
        self.camera_focus_push(**self.outro_focus_kwargs())


CH09_WORD_CUES = [
    ('s66.no_explanation', 'وزارة للعلوم والتكنولوجيا', 0.0),
    ('s67.founded_2003', 'ألفين وتلاثة', 3.2),
    ('s68.merged_2015', 'اندمجت', 6.5),
    ('s68.higher_ed', 'التعليم العالي', 8.2),
    ('s68.beat1', 'وقتها', 9.8),
    ('s69.nine_years', 'تسع سنين', 11.4),
    ('s70.law17', 'قانون سبعطعش', 14.6),
    ('s70.authority', 'هيئة البحث العلمي', 16.4),
    ('s71.four_thousand', 'أربعة آلاف', 19.6),
    ('s71.beat1', 'مختلفين', 20.67),
    ('s71.beat2', 'قرار بنقل', 21.73),
    ('s72.protests', 'بمظاهرات', 22.8),
    ('s72.jadriya', 'بالجادرية', 24.4),
    ('s72.beat1', 'بعدها أصدر', 25.51),
    ('s72.beat2', 'وامتيازات المنقولين', 26.51),
    ('s73.pm_guarantee', 'توجيه', 27.6),
    ('s73.not_law', 'مو قانون', 29.4),
    ('s74.court_case', 'طعن قضائي', 32.6),
    ('s74.how_transfer', 'شلون تنقل', 34.4),
    ('s76.research_future', 'البحث العلمي', 37.6),
    ('s76.beat1', 'يجيب ربح', 38.20),
    ('s76.beat2', 'العلوم', 38.70),
    ('s76.beat3', 'العلوم', 39.20),
    ('s76.long_term', 'طويل الأمد', 39.8),
    ('rehook.ch09_practical_wall', 'أكو مفاجأة أكبر تنتظركم بالتطبيق العملي', 41.6),
    ('s76.tail1', 'الإلكتروني من', 42.4),
    ('s76.tail2', 'يوصل', 43.2),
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
        self.cue_sound("alert", label="ch09.s66_no_explanation", at=self.cue_at("s66.no_explanation", 0.0))
        self.cue_sound("transition", label="ch09.s67_founded_2003", at=self.cue_at("s67.founded_2003", 3.2))
        self.cue_sound("counter_tick", label="ch09.s69_nine_years", at=self.cue_at("s69.nine_years", 11.4))
        self.cue_sound("counter_tick", label="ch09.s71_four_thousand", at=self.cue_at("s71.four_thousand", 19.6))
        self.cue_sound("hero_pop", label="ch09.s72_jadriya_protests", at=self.cue_at("s72.protests", 22.8))
        self.cue_sound("tension_swell", gain_db=-21.0, label="ch09.tension_court_challenge", at=self.cue_at("s74.court_case", 32.6))
        self.cue_sound("stinger", label="ch09.s74_court_challenge", at=self.cue_at("s74.court_case", 32.6))
        self.cue_sound("tension_riser", gain_db=-21.0, label="ch09.riser_practical_wall", at=self.cue_at("rehook.ch09_practical_wall", 41.6))
        self.cue_sound("stinger", label="ch09.rehook_practical_wall", at=self.cue_at("rehook.ch09_practical_wall", 41.6))

    def construct(self):
        self.run_standard_chapter()
        self.camera_focus_push(**self.outro_focus_kwargs(theta_deg=8.0))


CH10_WORD_CUES = [
    ('rehook.ch10_peak_payoff', 'وهنا', 0.0),
    ('s77.beat1', 'لو لا', 0.74),
    ('s77.disconnect', 'وينقطع الاتصال', 1.6),
    ('s78.obstacles', 'اتصال المواطن', 3.2),
    ('s78.beat1', 'أول خطوة', 4.25),
    ('s78.beat2', 'عليها صدك', 5.32),
    ('s79.paper', 'تعال راجع بالورق', 6.4),
    ('s80.gateways', 'Stripe و PayPal', 9.8),
    ('s80.beat1', 'فحسابه ما', 11.4),
    ('s81.two_layers', 'الدفع بواسطة كي', 13.0),
    ('s81.beat1', 'رسمياً واحداً', 13.92),
    ('s81.qigateway', 'عمولة الدفع بواسطة كي', 14.8),
    ('s81.beat2', 'دينار', 15.85),
    ('s81.beat3', 'والربط والدعم', 16.93),
    ('s81b.sale_100k', 'بيع مية ألف', 18.0),
    ('s81c.plan_limits', 'فيبقى', 21.4),
    ('s81c.third_plan', 'التطبيق المصغّر', 23.2),
    ('s81c.beat1', 'فالكلفة الحقيقية', 24.76),
    ('s81d.local', 'ثانياً، المحلي', 26.4),
    ('s81d.beat1', 'يكلف ألف', 27.26),
    ('s81d.beat2', 'الدفع ببطاقة', 28.14),
    ('s81d.beat3', 'المحلية', 28.93),
    ('s81d2.small', 'ثالثاً، العملية الصغيرة', 29.8),
    ('s81d2.beat1', 'العمولة صفر', 30.91),
    ('s81d2.beat2', 'بسياسة إرجاع', 32.04),
    ('s81e.alternatives', 'قنوات كي', 33.2),
    ('s81e.beat1', 'مقارنة بقية', 34.9),
    ('s82.system4', 'نظام التجارة الإلكترونية', 36.6),
    ('s82.beat1', 'المستهلك وبيانات', 37.7),
    ('s82.beat2', 'وعشرين', 38.88),
    ('s83.dispute', 'بنزاع الدفع', 40.0),
    ('s84.ai_ground', 'والكهرباء والتبريد', 43.4),
    ('s85.who_leads', 'جواب', 46.8),
    ('s86.sovereignty', 'عند', 50.2),
]


class Chapter10(ChapterDriver):
    chapter_id = "ch10"
    asr_file = "cues-ch08_10-asr.json"
    word_cues = CH10_WORD_CUES
    CAMERA_FOCUS_PUSHES = {
        "S78ThreeObstacles": focus(18.0, -12.0, 1.07, 0.65),
        "S80GatewaysUnavailable": focus(18.0, 10.0, 1.07, 0.65),
        "S81bSaleEffect": focus(20.0, 14.0, 1.08, 0.70),
        "S84AiNeedsGround": focus(22.0, -14.0, 1.08, 0.70),
        "S85WhoIsResponsible": focus(20.0, 12.0, 1.08, 0.70),
        "S86SameSlogan": focus(16.0, -10.0, 1.06, 0.60),
    }
    SHOTS = (
        _s10.S77AppBreaksDayOne, _s10.S78ThreeObstacles, _s10.S79ElectronicThenPaper,
        _s10.S80GatewaysUnavailable, _s10.S81QiGatewayFees, _s10.S81bSaleEffect,
        _s10.S81cGatewayCapMiniApp, _s10.S81dLocal, _s10.S81d2Small, _s10.S81eQiMerchantChannels,
        _s10.S82EcommerceSystem, _s10.S83NoDisputeMechanism, _s10.S84AiNeedsGround,
        _s10.S85WhoIsResponsible, _s10.S86SameSlogan,
    )
    RETENTION_BEATS = (
        ("rehook.ch10_peak_payoff", "ch10.rehook_peak_payoff", "peak_payoff_60_70"),
    )

    def cue_chapter_sfx(self):
        self.cue_sound("sub_drop", gain_db=-20.5, label="ch10.sub_drop_peak_payoff", at=self.cue_at("rehook.ch10_peak_payoff", 0.0))
        self.cue_sound("stinger", label="ch10.rehook_peak_payoff", at=self.cue_at("rehook.ch10_peak_payoff", 0.0))
        self.cue_sound("alert", label="ch10.s77_connection_drop", at=self.cue_at("s77.disconnect", 1.6))
        self.cue_sound("hero_pop", label="ch10.s80_gateways_blocked", at=self.cue_at("s80.gateways", 9.8))
        self.cue_sound("counter_tick", label="ch10.s81b_sale_100k_fee", at=self.cue_at("s81b.sale_100k", 18.0))
        self.cue_sound("tension_swell", gain_db=-21.0, label="ch10.tension_payment_dispute", at=self.cue_at("s83.dispute", 40.0))
        self.cue_sound("alert", label="ch10.s83_payment_dispute", at=self.cue_at("s83.dispute", 40.0))
        self.cue_sound("transition", label="ch10.s84_ai_ground", at=self.cue_at("s84.ai_ground", 43.4))
        self.cue_sound("riser", gain_db=-21.5, label="ch10.riser_digital_sovereignty", at=self.cue_at("s86.sovereignty", 50.2))
        self.cue_sound("stinger", label="ch10.s86_digital_sovereignty", at=self.cue_at("s86.sovereignty", 50.2))

    def construct(self):
        self.run_standard_chapter()
        self.camera_focus_push(**self.outro_focus_kwargs())


CH11_WORD_CUES = [
    ('s87.lead1', 'اختبار القيادة', 0.0),
    ('s87.lead2', 'تنعالج محلياً', 0.3),
    ('s87.lead3', 'يقود المنظومة', 0.6),
    ('s87.lead4', 'تكامل مو تداخل', 0.9),
    ('s87.lead5', 'السيادة الرقمية', 1.2),
    ('s87.lead6', 'يزيد التداخل', 1.5),
    ('s87.sensitive', 'بيانات حساسة', 1.8),
    ('s87.streams', 'جغرافية', 2.8),
    ('s90.unified_app', 'بتطبيق موحد', 4.6),
    ('s88.sectoral', 'ضوابط قطاعية', 7.8),
    ('s92b.committee', 'اللجنة العليا', 11.0),
    ('s92b.framework', 'لحوكمة البيانات', 13.0),
    ('s92b.beat1', 'قيادة', 14.54),
    ('s91.no_law', 'لحماية البيانات الشخصية', 16.2),
    ('s92.no_regulator', 'جهة رقابة مختصة', 19.4),
    ('s92.no_date', 'ولا تاريخ', 21.2),
    ('s89.who_sees', 'فمنو يطلع على البيانات', 24.4),
    ('s89.leaked', 'إذا تسربت', 26.6),
]


class Chapter11(ChapterDriver):
    chapter_id = "ch11"
    asr_file = "cues-ch11_14-asr.json"
    word_cues = CH11_WORD_CUES
    CAMERA_FOCUS_PUSHES = {
        "S87SensitiveTransfer": focus(18.0, -10.0, 1.07, 0.65),
        "S90OneRoofOneApp": focus(20.0, -14.0, 1.08, 0.70),
        "S92bDataGovernance": focus(18.0, 10.0, 1.07, 0.65),
        "S91AppWithoutLaw": focus(20.0, -12.0, 1.08, 0.70),
        "S89WhoSeesData": focus(20.0, 12.0, 1.08, 0.70),
    }
    SHOTS = (
        _s11.S87SensitiveTransfer, _s11.S90OneRoofOneApp, _s11.S88FearNotTransfer,
        _s11.S92bDataGovernance, _s11.S91AppWithoutLaw, _s11.S92NoDate, _s11.S89WhoSeesData,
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


CH12_WORD_CUES = [
    ('s93.lead1', 'حجة المؤيدين', 0.0),
    ('s93.lead2', 'رأي خبير', 0.6),
    ('s93.necessity', 'ضرورة وطنية', 1.2),
    ('s93b.ahmed_kazem', 'وأحمد كاظم', 3.2),
    ('s93b.condition', 'صلاحيات واضحة', 5.0),
    ('s93b.beat1', 'النقل جانت', 6.04),
    ('s93b.beat2', 'ألفين وخمسة', 7.16),
    ('s94.no_budget', 'ميزانية مستقلة', 8.2),
    ('s95.no_minister', 'بلا وزير', 11.4),
    ('s96.dedicated', 'وزارة مخصصة', 14.6),
    ('s97.sig_law', 'قانون التوقيع الإلكتروني', 17.8),
    ('s97.thirteen_years', 'تلطعش سنة', 19.8),
    ('s98.instructions', 'تعليمات رقم واحد', 23.0),
    ('s98.beat1', 'وصدرت عن', 24.6),
    ('s99.market', 'بالسوق', 26.2),
    ('s100.competitor', 'نافس الوزير', 29.4),
    ('s101.draft', 'مشروع قانون الاقتصاد الرقمي', 32.8),
    ('s101.tail1', 'صلاحيات', 33.6),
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
        self.cue_sound("hero_pop", label="ch12.s93_national_necessity", at=self.cue_at("s93.necessity", 0.0))
        self.cue_sound("tension_swell", gain_db=-21.0, label="ch12.rehook_clear_powers", at=self.cue_at("s93b.condition", 5.0))
        self.cue_sound("riser", gain_db=-21.5, label="ch12.rehook_thirteen_years", at=self.cue_at("s97.thirteen_years", 19.8))
        self.cue_sound("counter_tick", label="ch12.s97_thirteen_years", at=self.cue_at("s97.thirteen_years", 19.8))
        self.cue_sound("transition", label="ch12.s98_instructions_2025", at=self.cue_at("s98.instructions", 23.0))
        self.cue_sound("hero_pop", label="ch12.s99_market_activation", at=self.cue_at("s99.market", 26.2))
        self.cue_sound("sub_drop", gain_db=-20.5, label="ch12.rehook_competitor_risk", at=self.cue_at("s100.competitor", 29.4))
        self.cue_sound("alert", label="ch12.s100_competitor_risk", at=self.cue_at("s100.competitor", 29.4))
        self.cue_sound("stinger", label="ch12.s101_unsettled_draft", at=self.cue_at("s101.draft", 32.8))

    def construct(self):
        self.run_standard_chapter()
        self.camera_focus_push(**self.outro_focus_kwargs(theta_deg=8.0))


CH13_WORD_CUES = [
    ('s102.gtmi', 'قبل', 0.0),
    ('s102.beat1', 'متوسط بسيط', 0.65),
    ('s102.beat2', 'العراق بمؤشر', 1.35),
    ('s102.score', 'ستة وأربعين', 2.0),
    ('s102.beat3', 'منها', 3.59),
    ('s102.beat4', 'منشورة عن', 4.4),
    ('s102b.core', 'بالأنظمة الأساسية', 5.2),
    ('s103.services', 'وبتقديم الخدمات', 8.4),
    ('s105.engagement', 'بمشاركة المواطنين', 11.8),
    ('s104.enablers', 'وبالممكنات', 15.2),
    ('s107.gap', 'الفجوة حوكمة', 18.6),
    ('s107.beat1', 'تسعة وتسعين', 20.36),
    ('s106.rounded', 'أرقام المحاور مقرّبة', 22.0),
    ('s106.beat1', 'وتسعين اقتصاداً', 23.7),
    ('s108.saudi', 'والمجموعة', 25.4),
    ('s108.jordan', 'والأردن', 27.2),
    ('s108.beat1', 'وبقت سياسات', 28.97),
    ('s109.jordan_model', 'وياها', 30.6),
    ('s109.beat1', 'مو نسخة', 31.8),
    ('s109.lesson', 'جهة وحدة تقود', 33.0),
    ('s110.benchmark', 'المعيار', 36.2),
    ('s110.tail1', 'وحده', 37.0),
    ('s110.tail2', 'وقانون ما', 37.8),
]


class Chapter13(ChapterDriver):
    chapter_id = "ch13"
    asr_file = "cues-ch11_14-asr.json"
    word_cues = CH13_WORD_CUES
    CAMERA_FOCUS_PUSHES = {
        "S102GtmiRecall": focus(18.0, -12.0, 1.07, 0.65),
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
        self.cue_sound("tension_swell", gain_db=-21.5, label="ch13.rehook_gtmi_score", at=self.cue_at("s102.score", 2.0))
        self.cue_sound("counter_tick", label="ch13.s102_gtmi_46_4", at=self.cue_at("s102.score", 2.0))
        self.cue_sound("sub_drop", gain_db=-20.5, label="ch13.rehook_governance_gap", at=self.cue_at("s107.gap", 18.6))
        self.cue_sound("alert", label="ch13.s107_governance_gap", at=self.cue_at("s107.gap", 18.6))
        self.cue_sound("counter_tick", label="ch13.s106_core_total_3d", at=self.cue_at("s106.rounded", 22.0))
        self.cue_sound("hero_pop", label="ch13.s108_saudi_jordan", at=self.cue_at("s108.saudi", 25.4))
        self.cue_sound("tension_riser", gain_db=-21.0, label="ch13.rehook_single_entity", at=self.cue_at("s109.lesson", 33.0))
        self.cue_sound("transition", label="ch13.s109_single_entity", at=self.cue_at("s109.lesson", 33.0))
        self.cue_sound("stinger", label="ch13.s110_benchmark", at=self.cue_at("s110.benchmark", 36.2))

    def construct(self):
        self.run_standard_chapter()
        self.camera_focus_push(**self.outro_focus_kwargs())


CH14_WORD_CUES = [
    ('s111.three_tests', 'بالاختبارات الثلاثة', 0.0),
    ('s113.published_docs', 'بالوثائق المنشورة', 3.0),
    ('s114.hundred_days', 'أو', 6.2),
    ('s118.account', 'أولاً، الحساب', 9.4),
    ('s118.beat1', 'وخمسين مليون', 10.21),
    ('s118.beat2', 'ومقارنته على', 11.02),
    ('s118.beat3', 'الثلاثة أشهر', 11.78),
    ('s112.feasibility', 'ودراسة الجدوى', 12.6),
    ('s115.draft_law', 'يحسم', 15.8),
    ('s116.protect', 'ويحمي البيانات والباحثين', 19.0),
    ('s116.beat1', 'فهذا وحده', 20.67),
    ('s117.transparency', 'الشفافية ما تحققت', 22.2),
    ('s117.beat1', 'النقل والاتصالات', 23.24),
    ('s117.beat2', 'نفسها حطت', 24.36),
    ('s117b.start_end', 'بدايتها ونهايتها', 25.4),
    ('s119.transaction', 'وثالثاً، المعاملة', 28.6),
    ('s119.beat1', 'من الموبايل', 30.22),
    ('s122.verdict', 'الحكم بالنتائج', 31.8),
    ('s122.beat1', 'ولا كلفة', 33.4),
    ('s123.year_2015', 'بدمج ألفين وخمسطعش', 35.0),
    ('s121a.postponed', 'الخطر', 38.2),
    ('s121.return', 'وبالمتابعة', 41.4),
    ('s121.beat1', 'الدفع عليك', 42.46),
    ('s121.beat2', 'بعد', 43.56),
    ('s121b.who_pays', 'منو يدفع', 44.6),
    ('s121b.who_benefits', 'منو يستفيد', 46.6),
    ('s120.comments', 'الاختبارات', 49.8),
    ('s124.end_bridge', 'من الموبايل', 53.0),
    ('s124.followup', 'كدامكم', 55.6),
    ('s124.out', 'اللي', 58.6),
]


class Chapter14(ChapterDriver):
    chapter_id = "ch14"
    asr_file = "cues-ch11_14-asr.json"
    word_cues = CH14_WORD_CUES
    CAMERA_FOCUS_PUSHES = {
        "S111ThreeTests": focus(18.0, -12.0, 1.07, 0.65),
        "S114HundredDayPlan": focus(18.0, -10.0, 1.07, 0.65),
        "S119RealTransaction": focus(20.0, 12.0, 1.08, 0.70),
        "S122Verdict": focus(20.0, -12.0, 1.08, 0.70),
        "S123Year2015": focus(18.0, 10.0, 1.07, 0.65),
        "S121bWhoPaysWhoBenefits": focus(16.0, -10.0, 1.07, 0.65),
    }
    SHOTS = (
        _s14.S111ThreeTests, _s14.S113DraftDeadline, _s14.S114HundredDayPlan,
        _s14.S118TransparentAccount, _s14.S112FeasibilityStudy,
        _s14.S115DraftMustSettle, _s14.S116DataAndResearchers,
        _s14.S117PrepareNotPublish, _s14.S117bHundredDayRequirements,
        _s14.S119RealTransaction, _s14.S122Verdict, _s14.S123Year2015,
        _s14.S121aBudgetVotePostponed, _s14.S121DocumentedFollowUp,
        _s14.S121bWhoPaysWhoBenefits, _s14.S120CommentsQuestion, _s14.S124EndBridge,
    )

    RETENTION_BEATS = (
        ("s111.three_tests", "ch14.rehook_three_tests", "climax_rehook_ch14"),
        ("s117.transparency", "ch14.rehook_transparency_gap", "tension_rise_ch14"),
        ("s122.verdict", "ch14.rehook_results_verdict", "sub_drop_ch14"),
        ("s121b.who_pays", "ch14.rehook_who_pays_payoff", "closing_payoff_ch14"),
    )

    def cue_chapter_sfx(self):
        self.cue_sound("riser", gain_db=-21.5, label="ch14.rehook_three_tests", at=self.cue_at("s111.three_tests", 0.0))
        self.cue_sound("hero_pop", label="ch14.s111_three_tests", at=self.cue_at("s111.three_tests", 0.0))
        self.cue_sound("counter_tick", label="ch14.s114_hundred_days", at=self.cue_at("s114.hundred_days", 6.2))
        self.cue_sound("tension_riser", gain_db=-21.0, label="ch14.rehook_transparency_gap", at=self.cue_at("s117.transparency", 22.2))
        self.cue_sound("alert", label="ch14.s117_transparency_gap", at=self.cue_at("s117.transparency", 22.2))
        self.cue_sound("sub_drop", gain_db=-20.5, label="ch14.rehook_results_verdict", at=self.cue_at("s122.verdict", 31.8))
        self.cue_sound("stinger", label="ch14.s122_results_verdict", at=self.cue_at("s122.verdict", 31.8))
        self.cue_sound("counter_tick", label="ch14.s123_year_2015_warning", at=self.cue_at("s123.year_2015", 35.0))
        self.cue_sound("tension_swell", gain_db=-21.0, label="ch14.rehook_who_pays_payoff", at=self.cue_at("s121b.who_pays", 44.6))
        self.cue_sound("hero_pop", label="ch14.s121b_who_pays_payoff", at=self.cue_at("s121b.who_pays", 44.6))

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
