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
    build_dir = REPO_ROOT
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
    ("s01.plate", "معاملتك", 0.0),
    ("s01.iraq_pass", "عراق باس", 0.6),
    ("s01.q", "الثانية", 1.2),
    ("s01.cloud", "الحوسبة السحابية", 1.9),
    ("s01.google_cloud", "كوكل كلاود", 2.4),
    ("s01.sub", "التطبيقات", 2.8),
    ("s01.loop", "منو يدفع", 4.0),
    ("s01.out", "تخلصك من الورق", 5.0),
    ("s02.plate", "الوزارة", 5.6),
    ("s02.doc", "قرار", 6.8),
    ("s02.hero", "خمسمية وتسعين", 8.4),
    ("s02.out", "بلا قانون", 10.4),
    ("s03.plate", "رسوم", 11.0),
    ("s03.q", "ترفع", 12.2),
    ("s03.lab", "التوصيل", 13.6),
    ("s03.out", "مناصب", 15.2),
    ("s04.plate", "فلوسك", 15.8),
    ("s04.hero", "فلوسك", 17.0),
    ("s04.unit", "محور الاختبار", 18.6),
    ("s04.out", "الوزارة", 20.0),
    ("s05.plate", "مقياس", 20.6),
    ("s05.iraq.name", "العراق", 21.8),
    ("s05.iraq.value", "أقل من النصف", 23.2),
    ("s05.out", "درجات من مية", 26.4),
    ("s06.plate", "انولدت", 27.0),
    ("s06.clay", "ألواح الطين", 28.2),
    ("s06.now", "الدولة الرقمية", 29.8),
    ("s06.tag", "بلا مصدر رسمي منشور", 30.8),
    ("s06.out", "الحكم", 31.8),
    ("s07.plate", "البرلمان", 32.4),
    ("s07.keep", "الاقتصاد الرقمي والحوكمة", 33.6),
    ("s07.drop1", "والعلوم", 35.4),
    ("s07.drop2", "والتكنولوجيا", 36.8),
    ("s07.q", "بلا", 38.4),
    ("s07.out", "الاسم", 40.0),
    ("s08.plate", "المواطن", 40.6),
    ("s08.citizen", "يفتر", 41.8),
    ("s08.path", "بين ورق ومراجعات", 43.2),
    ("s08.door", "تخلصك من الورق", 46.0),
    ("s08.out", "منو يدفع", 47.8),
]


class Chapter01(ChapterDriver):
    opening_mode = True
    chapter_id = "ch01"
    asr_file = "cues-ch01-asr.json"
    word_cues = CH01_WORD_CUES
    CAMERA_FOCUS_PUSHES = {
        "S02NoLaw": focus(16.0, -10.0, 1.07, 0.65),
        "S05Gtmi": focus(20.0, 12.0, 1.08, 0.70),
        "S08PaperMaze": focus(18.0, -12.0, 1.07, 0.65),
    }
    SHOTS = (
        _s01.S01Hook, _s01.S02NoLaw, _s01.S03Pocket, _s01.S04Dollar,
        _s01.S05Gtmi, _s01.S06Title, _s01.S07NameShrink, _s01.S08PaperMaze,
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
        self.cue_sound("transition", label="ch01.s08_paper_maze_exit", at=self.cue_at("s08.door", 46.0))

    def construct(self):
        self.run_standard_chapter()
        self.camera_focus_push(**self.outro_focus_kwargs(zoom=1.05, phi_deg=12.0, theta_deg=-8.0))


CH02_WORD_CUES = [
    ("S09:الاستعداد", "الاستعداد", 0.0),
    ("S09:لإطلاقه", "لإطلاقه", 1.4),
    ("S09:خدمات", "خدمات", 2.9),
    ("S10:وقبله", "وقبله", 5.2),
    ("S10:بوابة", "بوابة", 6.6),
    ("S12:نيسان", "بنيسان", 9.0),
    ("S12:ألف", "لألف", 10.4),
    ("S12:خدماتها", "خدماتها", 11.8),
    ("S12:اليوم", "اليوم", 13.2),
    ("S11:إلكترونية", "إلكترونية", 15.6),
    ("S11:ورقية", "ورقية", 17.2),
    ("S13:الاسم", "الاسم", 20.0),
    ("S13:نفسه", "نفسه", 21.3),
    ("S13:انستعمل", "انستعمل", 22.6),
    ("S13:كورونا", "كورونا", 24.0),
    ("S13:شهاداتها", "وشهاداتها", 25.4),
    ("S14:فالاختبار", "فالاختبار", 28.0),
    ("S14:عراق", "عراق", 29.2),
    ("S14:يوحّد", "يوحّد", 30.5),
    ("S14:لو", "لو", 31.8),
    ("S14:يكررها", "يكررها", 33.0),
    ("rehook.ch02_zero_cash", "بس السؤال الأهم بعده جاي", 34.4),
    ("S15:الهدف", "الهدف", 35.8),
    ("S15:صفر", "صفر", 37.0),
    ("S15:نقد", "نقد", 38.2),
    ("S15:بالحرف", "بالحرف", 39.6),
    ("S15:تقليل", "تقليل", 41.0),
    ("S16:تقني", "تقني", 43.6),
    ("S16:الدينار", "الدينار", 45.0),
    ("S16:الإلكتروني", "الإلكتروني", 46.4),
    ("S16:البنك", "البنك", 47.8),
    ("S16:المركزي", "المركزي", 49.2),
    ("S17:أيلول", "أيلول", 52.0),
    ("S17:حوالي", "حوالي", 53.3),
    ("S17:أربعة", "أربعة", 54.6),
    ("S17:وتسعين", "وتسعين", 55.9),
    ("S17:العملة", "العملة", 57.2),
    ("S17:المصدرة", "المصدرة", 58.6),
    ("S17:التداول", "التداول", 60.0),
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
    ("S18:توطين", "توطين", 0.0),
    ("S18:البيانات", "البيانات", 1.2),
    ("S18:داخل", "داخل", 2.5),
    ("S18:البلد", "البلد", 3.8),
    ("S18:سحابة", "السحابة", 5.2),
    ("S18:حماية", "حماية", 6.4),
    ("S19:انفتح", "انفتح", 7.8),
    ("S19:وعشرين", "وعشرين", 9.2),
    ("S19:مذكرة", "مذكرة", 10.8),
    ("S19:وطنية", "وطنية", 12.2),
    ("rehook.ch03_google_reality", "اجتمع الوزير ويا مدير كوكل الإقليمي", 13.6),
    ("S19b:اجتمع", "اجتمع", 15.0),
    ("S19b:كوكل", "كوكل", 16.4),
    ("S19b:كوميرس", "كوميرس", 17.8),
    ("S19b:مذكرة", "مذكرة", 19.2),
    ("S19b:وقّعت", "وقّعت", 20.6),
    ("S19b:استعداد", "استعدادها", 22.0),
    ("S19b:مشتغل", "مشتغل", 23.4),
    ("S19b:ملزماً", "ملزماً", 24.8),
    ("S20:تكملون", "تكملون", 27.6),
    ("S20:الموجود", "الموجود", 29.0),
    ("S20:خط ثاني بصفّه؟", "خط ثاني بصفّه؟", 30.6),
    ("S20:يملك", "يملك", 32.4),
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
    ("s32.ring", "قارنوا", 0.00),
    ("s32.arc", "غطى", 1.15),
    ("s32.centre", "ثمانية", 2.30),
    ("s32.drop", "الإيرادات", 3.45),
    ("s32.other_arc", "وغير", 4.60),
    ("s32.leader", "النفطية", 5.75),
    ("s32.other", "خمسطعش", 6.90),
    ("s31.sheet", "وبسعر", 9.00),
    ("s31.label", "للمصارف", 10.15),
    ("s31.hero", "ألف", 11.30),
    ("s31.unit", "للدولار", 12.45),
    ("s33.year", "غير", 14.50),
    ("s33.hero", "أحدعش", 15.65),
    ("s33.approx", "مليار", 16.80),
    ("s33.customs", "المستحيل", 17.95),
    ("s33b.day", "ميتين", 20.50),
    ("s33b.tax", "فالأربعة", 22.75),
    ("s33b.half", "نص", 25.00),
    ("rehook.ch05_customs_reality", "والكمارك وحدها", 26.50),
    ("s34.cables", "والكمارك", 28.00),
    ("s34.box", "وحدها", 29.15),
    ("s34.hero", "وتريليونين", 30.30),
    ("s34.approx", "أكثر", 31.45),
    ("s34.quay_gold", "فإذا", 32.60),
    ("s34.quay_rest", "المقصود", 33.75),
    ("s34.threshold", "الكمارك", 36.60),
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
    ("s35.tower_lab", "فوك", 69.25),
    ("cta.midroll_subscribe", "فاشتركوا من هسه حتى توصلكم المقارنة", 70.00),
    ("s36.promise", "خلصنا", 70.80),
    ("s36.useful", "ممكن", 71.95),
    ("s36.second", "للثانية", 73.10),
    ("s36.narrow", "بالتعريف", 74.25),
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
        _s05.S32OilShare, _s05.S31Accounts2025, _s05.S33NonOilTotal,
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
    ("s37.road", "أول", 0.70),
    ("s37.apr", "سنة", 1.85),
    ("s37.sep", "لأيلول", 3.00),
    ("s37.jun", "بحزيران", 4.15),
    ("s37.oct", "بيوم", 5.30),
    ("s38.adviser", "كمستشار", 8.85),
    ("s38.idea", "بدايتها", 10.00),
    ("s38.overlap", "تداخلت", 11.15),
    ("s38.badge", "أربعة", 12.30),
    ("s39.feasibility", "بحزيران", 15.85),
    ("s39.hero", "مية", 17.00),
    ("s39.reported", "بلا", 18.15),
    ("s39.two", "وثيقتين", 19.30),
    ("s39.verify", "التحقق", 22.20),
    ("s40.darraji", "الدراجي", 25.15),
    ("s40.right_words", "يكول", 26.30),
    ("s40.left_words", "الحقيبة", 28.60),
    ("s40.vs", "الولادة", 29.75),
    ("s41.thread_r", "والروايتان", 33.30),
    ("s41.right", "أحد", 34.45),
    ("s41.thread_l", "الثانية", 35.60),
    ("s41.left", "الحقيبة", 36.75),
    ("s41.knot", "مشروع", 37.90),
    ("s41.verdict", "مشروع", 39.05),
    ("rehook.ch06_budget_stakes", "بس قبل لا نحكم على ولادة الوزارة", 40.80),
    ("s42.rows", "بيوم", 42.60),
    ("s42.hands", "التصويت", 43.75),
    ("s42.box", "البرلمان", 44.90),
    ("s42.ballot", "التصويت", 46.05),
    ("s42.check", "نالوا", 47.20),
    ("s42.vote", "بيوم", 48.35),
    ("s42.minister", "محمد", 49.50),
    ("s43.crane", "ومنو", 53.05),
    ("s43.masters", "ماجستير", 54.20),
    ("s43.reconstruction", "للإعمار", 55.35),
    ("s43.industry", "للصناعة", 56.50),
    ("s43.name", "يقودها", 57.65),
    ("s44.belt", "ورأس", 61.20),
    ("s44.military", "التصنيع", 62.35),
    ("s44.adviser", "مستشار", 63.50),
    ("s44.digital", "تكفي", 64.65),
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
    ("s45.question", "أعلنت", 0.70),
    ("s45.huquq", "حقوق", 1.85),
    ("s45.ishraqa", "وإشراقة", 3.00),
    ("s45.abshir", "وأبشر", 4.15),
    ("s45.badr", "بدر", 5.30),
    ("s45.independents", "ومستقلين", 6.45),
    ("s46.table", "اعتراض", 10.00),
    ("s46.hero", "خمسة", 12.65),
    ("s46.reasons", "الحكومة", 13.80),
    ("s47.seats", "حضر", 17.50),
    ("s47.present", "ميتين", 18.65),
    ("s47.total", "تلثمية", 19.80),
    ("s47.absent", "ثمانية", 20.95),
    ("s48.declared", "ثمنطعش", 24.00),
    ("s48.q", "فما", 25.15),
    ("s48.absent", "الغايبين", 26.30),
    ("s49.door", "لباب", 29.85),
    ("s49.door_lab", "محاصصة", 31.00),
    ("s49.posts", "المناصب", 33.30),
    ("s49.wanted", "تقلل", 34.45),
    ("s50.who", "هيام", 38.00),
    ("s50.trunk", "وحذّرت", 39.15),
    ("s50.branches", "الهيكل", 40.30),
    ("s50.dept", "خمسة", 41.45),
    ("s50.leaves", "وعشرات", 42.60),
    ("s50.section", "خمسة", 43.75),
    ("s51.departments", "خمسة", 47.30),
    ("s51.dozens", "وعشرات", 48.45),
    ("s51.over75", "وبعض", 49.60),
    ("s51.unit", "وحدة", 50.75),
    ("s51.transcript", "المؤتمر", 53.65),
    ("s52.question", "واستشهدت", 56.60),
    ("s52.cited", "تسعمية", 57.75),
    ("s52.circulated", "خمسمية", 58.90),
    ("s52.clash", "بينما", 60.05),
    ("s52b.start300", "تلثمية", 61.20),
    ("s52b.to600", "ستمية", 62.35),
    ("s52b.question", "تشمل", 63.50),
    ("s52b.staff4000", "أربعة", 64.65),
    ("s53.building", "قسم", 68.20),
    ("s53.roof", "شعبة", 69.35),
    ("s53.crane", "مناصب", 70.50),
    ("s53.late", "منين", 71.65),
    ("rehook.ch07_pocket_tax", "والسؤال اللي يهم جيبك أكثر من عدد الأقسام", 72.20),
    ("s53e.discussed", "بخمسطعش", 72.80),
    ("s53e.statement", "بيان", 73.95),
    ("s53e.reports", "تقارير", 75.10),
    ("s53e.two", "روايتان", 76.25),
    ("s53e.update", "تأجل", 77.40),
    ("s53b.draft", "موازنة", 78.55),
    ("s53b.ten", "عشرة", 79.70),
    ("s53b.scope", "الهاتف", 80.85),
    ("s53b.description", "وصفها", 82.00),
    ("s53b.draft_note", "الرسمي", 83.15),
    ("s53f.attrib", "المرسومي", 86.70),
    ("s53f.fees", "رسوم", 87.85),
    ("s53f.creators", "وصناع", 89.00),
    ("s53f.norate", "بلا", 90.15),
    ("s53c.article", "تسعطعش", 93.70),
    ("s53c.attrib", "استعراض", 94.25),
    ("s53c.who", "الوزراء", 94.85),
    ("s53c.retain", "والاحتفاظ", 96.00),
    ("s53c.eighty", "بثمانين", 97.15),
    ("s53c.includes", "تشمل", 98.30),
    ("s53d.twenty", "عشرين", 101.85),
    ("s53d.cancelled", "ألغى", 103.00),
    ("s53d.ten", "العشرة", 104.15),
    ("s53d.basis", "أساس", 105.30),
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
        _s07.S51SecondFormula, _s07.S52Number950vs590, _s07.S52bStaff300to600,
        _s07.S53PostsBeforeBudget, _s07.S53ETwoBudgetDates, _s07.S53BBudgetTax10,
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
    word_cues = CH08_WORD_CUES
    CAMERA_FOCUS_PUSHES = {
        "S54NotFromZero": focus(18.0, -10.0, 1.07, 0.65),
        "S55SevenDirectorates": focus(24.0, -15.0, 1.08, 0.70),
        "S56TheCompany": focus(20.0, 14.0, 1.07, 0.65),
        "S62NameShrunk": focus(18.0, -12.0, 1.07, 0.65),
    }
    SHOTS = (
        _s08.S54NotFromZero, _s08.S55SevenDirectorates, _s08.S56TheCompany,
        _s08.S57StaffWithoutAssets, _s08.S59WhereFrom, _s08.S60BuiltOnTransferred,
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
    ("s66.no_explanation", "بلا تفسير رسمي", 0.0),
    ("s67.founded_2003", "ألفين وتلاثة", 3.2),
    ("s68.merged_2015", "اندمجت", 6.5),
    ("s68.higher_ed", "التعليم العالي", 8.2),
    ("s69.nine_years", "تسع سنين", 11.4),
    ("s70.law17", "قانون سبعطعش", 14.6),
    ("s70.authority", "هيئة البحث العلمي", 16.4),
    ("s71.four_thousand", "أربعة آلاف", 19.6),
    ("s72.protests", "بمظاهرات", 22.8),
    ("s72.jadriya", "بالجادرية", 24.4),
    ("s73.pm_guarantee", "توجيه", 27.6),
    ("s73.not_law", "مو قانون", 29.4),
    ("s74.court_case", "طعن قضائي", 32.6),
    ("s74.how_transfer", "شلون تنقل", 34.4),
    ("s76.research_future", "البحث العلمي", 37.6),
    ("s76.long_term", "طويل الأمد", 39.8),
    ("rehook.ch09_practical_wall", "أكو مفاجأة أكبر تنتظركم بالتطبيق العملي", 41.6),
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
    ("rehook.ch10_peak_payoff", "النتيجة الفاصلة باختبار الحساب والقانون سوا واضحة هسه", 0.0),
    ("s77.disconnect", "وينقطع الاتصال", 1.6),
    ("s78.obstacles", "اتصال المواطن", 3.2),
    ("s79.paper", "تعال راجع بالورق", 6.4),
    ("s80.gateways", "Stripe وPayPal", 9.8),
    ("s81.two_layers", "الدفع بواسطة كي", 13.0),
    ("s81.qigateway", "عمولة الدفع بواسطة كي", 14.8),
    ("s81b.sale_100k", "بيع مية ألف", 18.0),
    ("s81c.plan_limits", "حد أعلى خمسين ألف", 21.4),
    ("s81c.third_plan", "التطبيق المصغّر", 23.2),
    ("s81d.local", "ثانياً، المحلي", 26.4),
    ("s81d2.small", "ثالثاً، العملية الصغيرة", 29.8),
    ("s81e.alternatives", "قنوات كي", 33.2),
    ("s82.system4", "نظام التجارة الإلكترونية", 36.6),
    ("s83.dispute", "بنزاع الدفع", 40.0),
    ("s84.ai_ground", "والكهرباء والتبريد", 43.4),
    ("s85.who_leads", "منو يقود المنظومة", 46.8),
    ("s86.sovereignty", "السيادة الرقمية", 50.2),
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
        _s10.S80GatewaysUnavailable, _s10.S81CommissionCap, _s10.S81bSaleEffect,
        _s10.S81cPlanLimits, _s10.S81dLocal, _s10.S81d2Small, _s10.S81eAlternatives,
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
    word_cues = CH11_WORD_CUES
    CAMERA_FOCUS_PUSHES = {
        "S87SensitiveTransfer": focus(18.0, -10.0, 1.07, 0.65),
        "S90OneRoofOneApp": focus(20.0, -14.0, 1.08, 0.70),
        "S92bDataGovernance": focus(18.0, 10.0, 1.07, 0.65),
        "S91DraftOnly": focus(20.0, -12.0, 1.08, 0.70),
        "S89WhoSeesData": focus(20.0, 12.0, 1.08, 0.70),
    }
    SHOTS = (
        _s11.S87SensitiveTransfer, _s11.S90OneRoofOneApp, _s11.S88FearNotTransfer,
        _s11.S92bDataGovernance, _s11.S91DraftOnly, _s11.S92NoDate, _s11.S89WhoSeesData,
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
    ("s93.necessity", "ضرورة وطنية", 0.0),
    ("s93b.ahmed_kazem", "وأحمد كاظم", 3.2),
    ("s93b.condition", "صلاحيات واضحة", 5.0),
    ("s94.no_budget", "ميزانية مستقلة", 8.2),
    ("s95.no_minister", "بلا وزير", 11.4),
    ("s96.dedicated", "وزارة مخصصة", 14.6),
    ("s97.sig_law", "قانون التوقيع الإلكتروني", 17.8),
    ("s97.thirteen_years", "تلطعش سنة", 19.8),
    ("s98.instructions", "تعليمات رقم واحد", 23.0),
    ("s99.market", "بالسوق", 26.2),
    ("s100.competitor", "نافس الوزير", 29.4),
    ("s101.draft", "مشروع قانون الاقتصاد الرقمي", 32.8),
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
    ("s102.gtmi", "نضج الحكومة الرقمية", 0.0),
    ("s102.score", "ستة وأربعين", 2.0),
    ("s102b.core", "بالأنظمة الأساسية", 5.2),
    ("s103.services", "وبتقديم الخدمات", 8.4),
    ("s105.engagement", "بمشاركة المواطنين", 11.8),
    ("s104.enablers", "وبالممكنات", 15.2),
    ("s107.gap", "الفجوة حوكمة", 18.6),
    ("s106.rounded", "أرقام المحاور مقرّبة", 22.0),
    ("s108.saudi", "السعودية", 25.4),
    ("s108.jordan", "والأردن", 27.2),
    ("s109.jordan_model", "وزارة اقتصاد رقمي وريادة", 30.6),
    ("s109.lesson", "جهة وحدة تقود", 33.0),
    ("s110.benchmark", "المعيار", 36.2),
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
    ("s111.three_tests", "بالاختبارات الثلاثة", 0.0),
    ("s113.published_docs", "بالوثائق المنشورة", 3.0),
    ("s114.hundred_days", "خطة مية يوم", 6.2),
    ("s118.account", "أولاً، الحساب", 9.4),
    ("s112.feasibility", "ودراسة الجدوى", 12.6),
    ("s115.draft_law", "ثانياً، القانون", 15.8),
    ("s116.protect", "ويحمي البيانات والباحثين", 19.0),
    ("s117.transparency", "الشفافية ما تحققت", 22.2),
    ("s117b.start_end", "بدايتها ونهايتها", 25.4),
    ("s119.transaction", "وثالثاً، المعاملة", 28.6),
    ("s122.verdict", "الحكم بالنتائج", 31.8),
    ("s123.year_2015", "بدمج ألفين وخمسطعش", 35.0),
    ("s121a.postponed", "والموازنة بنصها الرسمي", 38.2),
    ("s121.return", "وبالمتابعة", 41.4),
    ("s121b.who_pays", "منو يدفع", 44.6),
    ("s121b.who_benefits", "منو يستفيد", 46.6),
    ("s120.comments", "بالتعليقات", 49.8),
    ("s124.end_bridge", "من الموبايل", 53.0),
    ("s124.followup", "كدامكم", 55.6),
    ("s124.out", "الاختبارات", 58.6),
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
        _s14.S121aBudgetVotePostponed, _s14.S121SubscribeReturn,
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
