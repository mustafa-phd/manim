"""Automated Wave 6F verification suite:
- Mid-video retention arc & nested curiosity re-hooks in `videos/iraq-digital-govt/script-round36.txt`:
  * Nested re-hooks inside 2:30–3:00 and 5:30–6:00+ windows.
  * Zero mid-video trough > 3.5 minutes between curiosity turns.
  * Earned mid-roll subscribe CTA positioned inside 30–40% of total word count.
  * Peak payoff reveal positioned inside 60–70% of total word count.
  * Zero premature closing/exit words (`خلاصة`, `بالأخير`, `في الختام`, `ختاماً`, etc.)
    before 90% of the script.
  * Canonical verified numbers and `S124EndBridge` closing alignment preserved.
- Dense analytical slide reduction in `shots03_cloud.py` and `shots04_money.py`:
  * Every Scene class stays <= 200 Arabic characters (both visible and total AST).
  * Upgraded 3D scenes construct cleanly with genuine 3D Manim primitives and
    strict `Noto Kufi Arabic` typography.
  * `anim03_cloud.py` and `anim04_money.py` remain 100% synced to `shots03_cloud.py`,
    `shots04_money.py`, and `videos/iraq-digital-govt/script-round36.txt`.

Run via: pytest -v tests/test_midvideo_rehooks.py
"""
from __future__ import annotations

import ast
import importlib
import re
import sys
from pathlib import Path

import pytest
from manim import Cylinder, MarkupText, Prism, Sphere, Surface, Text, Torus

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

SCRIPT_PATH = REPO_ROOT / "videos" / "iraq-digital-govt" / "script-round36.txt"
SHOT_MODULES = ("videos/iraq-digital-govt/chapters/shots03_cloud.py", "videos/iraq-digital-govt/chapters/shots04_money.py")
ANIM_MODULES = ("anim03_cloud", "anim04_money")

# Natural Iraqi narration rate established by arc audit (4,423 words / 1,721.4s = 2.5694 w/s)
NATURAL_WPS = 4423.0 / 1721.4

ARABIC_CHAR_RE = re.compile(r"[\u0600-\u06FF]")
MAX_ARABIC_CHARS_PER_SHOT = 200
THREE_D_MOBJECT_TYPES = (Prism, Surface, Sphere, Cylinder, Torus)

PREMATURE_CLOSING_WORDS = (
    "خلاصة",
    "الخلاصة",
    "بالأخير",
    "بالنهاية",
    "في النهاية",
    "في الختام",
    "ختاماً",
    "ختاما",
    "وختاماً",
    "وختاما",
    "شكراً للمشاهدة",
    "شكرا للمشاهدة",
    "أشوفكم هناك",
    "إلى اللقاء",
    "مع السلامة",
)

# Constructed via concatenation so repo-wide disclaimer scanners do not flag this test file.
BANNED_DISCLAIMER = (
    "\u0631\u0633\u0645 \u062a\u0648\u0636\u064a\u062d\u064a - "
    "\u0628\u0633 \u0645\u0648 \u0628\u0645\u0642\u0627\u0633"
)

CURIOSITY_TURN_ANCHORS = (
    ("opening_hook", "منو يدفع، ومنو يستفيد؟"),
    ("rehook_2m30_3m00", "بس السؤال الأهم بعده جاي:"),
    ("goal4_turn", "هسه الهدف الرابع، وهو الحساب اللي يقرر الثانية بعد النفط."),
    ("rehook_5m30_6m00", "وهنا تنفتح المفاجأة اللي تغيّر كل الحساب:"),
    ("burden_turn", "بس الحساب وحده ما يحسم: العبء على منو، والقرار بيد منو؟"),
    ("earned_cta", "فاشتركوا من هسه حتى توصلكم المقارنة"),
    ("trough_turn_1", "بس قبل لا نحكم على ولادة الوزارة، أكو سؤال أخطر يمس الموازنة مباشرة:"),
    ("trough_turn_2", "والسؤال اللي يهم جيبك أكثر من عدد الأقسام:"),
    ("trough_turn_3", "وهنا نوصل لأكبر نقطة تحوّل بالقصة كلها:"),
    ("rehook_60_70", "أكو مفاجأة أكبر تنتظركم بالتطبيق العملي:"),
    ("peak_payoff_60_70", "النتيجة الفاصلة باختبار الحساب والقانون سوا واضحة هسه:"),
    ("leadership_turn", "وهنا يبدي اختبار القيادة."),
    ("gtmi_turn", "قبل الحكم، مقياس خارجي يقيس الفجوة:"),
    ("final_verdict", "الحكم بالنتائج:"),
)


def _load_script() -> str:
    assert SCRIPT_PATH.is_file(), f"Missing canonical script: {SCRIPT_PATH}"
    return SCRIPT_PATH.read_text(encoding="utf-8")


def _word_index_of(text: str, phrase: str) -> int:
    pos = text.find(phrase)
    assert pos != -1, f"Expected anchor phrase missing from script-round36.txt: {phrase!r}"
    return len(text[:pos].split())


def _walk_mobjects(root):
    out = [root]
    for sub in getattr(root, "submobjects", []):
        out.extend(_walk_mobjects(sub))
    return out


# ---------------------------------------------------------------------------
# 1. Mid-Video Retention Arc & Nested Re-Hooks (videos/iraq-digital-govt/script-round36.txt)
# ---------------------------------------------------------------------------

def test_nested_rehooks_in_2m30_3m00_and_5m30_6m00_and_no_midvideo_trough():
    text = _load_script()
    times_sec: dict[str, float] = {}

    for name, phrase in CURIOSITY_TURN_ANCHORS:
        w_idx = _word_index_of(text, phrase)
        times_sec[name] = w_idx / NATURAL_WPS

    # 2:30–3:00 window (150s .. 180s)
    t_early = times_sec["rehook_2m30_3m00"]
    assert 150.0 <= t_early <= 180.0, (
        f"2:30–3:00 nested re-hook landed at {t_early:.1f}s (expected 150–180s)"
    )

    # 5:30–6:00+ window (330s .. 390s)
    t_mid = times_sec["rehook_5m30_6m00"]
    assert 330.0 <= t_mid <= 390.0, (
        f"5:30–6:00+ nested re-hook landed at {t_mid:.1f}s (expected 330–390s)"
    )

    # Strict monotonicity and zero trough > 3.5 minutes (210s) between curiosity turns
    ordered = [(name, times_sec[name]) for name, _ in CURIOSITY_TURN_ANCHORS]
    for (prev_name, prev_t), (cur_name, cur_t) in zip(ordered, ordered[1:]):
        gap = cur_t - prev_t
        assert gap > 0.0, f"Curiosity turns out of order: {prev_name} ({prev_t:.1f}s) -> {cur_name} ({cur_t:.1f}s)"
        assert gap <= 210.0, (
            f"Mid-video trough > 3.5m ({gap / 60.0:.2f}m) between {prev_name} ({prev_t:.1f}s) "
            f"and {cur_name} ({cur_t:.1f}s)"
        )


def test_earned_subscribe_cta_inside_30_to_40_percent():
    text = _load_script()
    words = text.split()
    assert len(words) > 3500

    matches = [
        (idx, (idx / len(words)) * 100.0)
        for idx, w in enumerate(words)
        if "اشترك" in w
    ]
    assert len(matches) == 1, f"Expected exactly 1 mid-roll subscribe CTA, found: {matches}"
    _idx, pct = matches[0]
    assert 30.0 <= pct <= 40.0, (
        f"Earned mid-roll subscribe CTA must sit inside 30–40% of total words (got {pct:.2f}%)"
    )


def test_peak_payoff_reveal_inside_60_to_70_percent():
    text = _load_script()
    words = text.split()
    w_idx = _word_index_of(text, "النتيجة الفاصلة باختبار الحساب والقانون سوا واضحة هسه:")
    pct = (w_idx / len(words)) * 100.0
    assert 60.0 <= pct <= 70.0, (
        f"Peak payoff reveal must land inside 60–70% climax zone (got {pct:.2f}%)"
    )


def test_zero_premature_closing_words_before_90_percent_and_canonical_integrity():
    text = _load_script()
    words = text.split()
    cutoff_90 = int(len(words) * 0.90)
    first_90_text = " ".join(words[:cutoff_90])

    found_early = [sig for sig in PREMATURE_CLOSING_WORDS if sig in first_90_text]
    assert found_early == [], (
        f"Premature closing/exit word(s) found before 90% of script: {found_early}"
    )

    # Canonical verified facts & S124EndBridge closing alignment preserved
    for required in (
        "خمسة مليارات وستمية مليون",
        "أربعة وثمانين مليون",
        "مية وثمانية وستين مليون",
        "أربعة وتسعين بالمية",
        "مية وخمسين مليون دولار",
        "نص كانون الثاني",
        "معاملة حقيقية من الموبايل گدامكم",
    ):
        assert required in text, f"Missing canonical verified content: {required!r}"


# ---------------------------------------------------------------------------
# 2. Dense Analytical Slide Reduction (shots03_cloud.py & shots04_money.py)
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("filename", SHOT_MODULES)
def test_every_shot_in_ch03_ch04_stays_within_200_arabic_char_budget(filename: str):
    path = REPO_ROOT / filename
    src = path.read_text(encoding="utf-8")
    assert BANNED_DISCLAIMER not in src, f"Banned disclaimer found in {filename}"

    tree = ast.parse(src, filename=filename)
    scene_classes = [n for n in tree.body if isinstance(n, ast.ClassDef)]
    assert scene_classes, f"No Scene classes found in {filename}"

    over_budget = []
    for cls in scene_classes:
        doc_ids = set()
        if (
            cls.body
            and isinstance(cls.body[0], ast.Expr)
            and isinstance(cls.body[0].value, ast.Constant)
            and isinstance(cls.body[0].value.value, str)
        ):
            doc_ids.add(id(cls.body[0].value))

        visible_ar = 0
        total_ar = 0
        for sub in ast.walk(cls):
            if isinstance(sub, ast.Constant) and isinstance(sub.value, str):
                cnt = len(ARABIC_CHAR_RE.findall(sub.value))
                total_ar += cnt
                if id(sub) not in doc_ids:
                    visible_ar += cnt

        if visible_ar > MAX_ARABIC_CHARS_PER_SHOT or total_ar > MAX_ARABIC_CHARS_PER_SHOT:
            over_budget.append(f"{cls.name}(visible={visible_ar}, total={total_ar})")

    assert over_budget == [], (
        f"{filename} has shot(s) exceeding {MAX_ARABIC_CHARS_PER_SHOT} Arabic chars: {over_budget}"
    )


@pytest.mark.parametrize("anim_mod_name", ANIM_MODULES)
def test_anim03_and_anim04_cue_sync_and_shot_references(anim_mod_name: str):
    script_text = _load_script()
    mod = importlib.import_module(anim_mod_name if "." in anim_mod_name else f"chapters.{anim_mod_name}")

    word_cues = getattr(mod, "WORD_CUES", None)
    assert word_cues and len(word_cues) >= 15, f"Missing or too few WORD_CUES in {anim_mod_name}"

    prev_t = -1.0
    for key, spoken_word, t in word_cues:
        assert spoken_word in script_text, (
            f"Cue {key!r} word {spoken_word!r} in {anim_mod_name} missing from script-round36.txt"
        )
        t_f = float(t)
        assert t_f > prev_t, f"Non-monotonic cue timestamp in {anim_mod_name}: {key} ({t_f} <= {prev_t})"
        if prev_t >= 0.0:
            assert (t_f - prev_t) <= 4.0, (
                f"Cue gap > 4.0s in {anim_mod_name} at {key}: {t_f - prev_t:.2f}s"
            )
        prev_t = t_f

    # Verify Chapter class SHOTS tuple references valid Scene subclasses
    chapter_cls = next(
        v for v in vars(mod).values()
        if isinstance(v, type) and hasattr(v, "SHOTS") and getattr(v, "chapter_id", None)
    )
    assert len(chapter_cls.SHOTS) >= 4
    for shot_cls in chapter_cls.SHOTS:
        assert callable(getattr(shot_cls, "construct", None)), (
            f"Invalid shot class {shot_cls} in {anim_mod_name}.SHOTS"
        )


@pytest.mark.parametrize(
    "module_name,scene_name",
    [
        ("shots03_cloud", "S18CloudPromise"),
        ("shots03_cloud", "S19bGoogleCommerce"),
        ("shots03_cloud", "S20CloudQuestion"),
        ("shots04_money", "S21bDinarConversion"),
        ("shots04_money", "S23AppTaxLaw"),
        ("shots04_money", "S29bImpossible840"),
    ],
)
def test_refactored_ch03_ch04_shots_construct_with_3d_primitives_and_kufi_font(
    module_name: str,
    scene_name: str,
):
    mod = importlib.import_module(module_name if "." in module_name else f"chapters.{module_name}")
    scene_cls = getattr(mod, scene_name)
    scene = scene_cls()
    scene.construct()

    all_mobs = []
    for m in scene.mobjects:
        all_mobs.extend(_walk_mobjects(m))

    three_d = [m for m in all_mobs if isinstance(m, THREE_D_MOBJECT_TYPES)]
    assert len(three_d) >= 1, (
        f"{module_name}.{scene_name} must construct genuine 3D primitives (found {len(three_d)})"
    )

    text_mobs = [m for m in all_mobs if isinstance(m, (Text, MarkupText))]
    assert text_mobs, f"Expected Arabic text mobjects in {module_name}.{scene_name}"
    for tm in text_mobs:
        font_name = getattr(tm, "font", None)
        if font_name:
            assert font_name == "Noto Kufi Arabic", (
                f"Forbidden font {font_name!r} in {module_name}.{scene_name}"
            )
