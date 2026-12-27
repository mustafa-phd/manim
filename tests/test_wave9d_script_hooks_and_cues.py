"""Comprehensive Wave 9D verification suite (Insights 7aee77dd & 6e849b9c):

1. Opening 60s of `videos/iraq-digital-govt/script-round36.txt` naturally weaves in the title entity
   (`عراق باس`) and target search phrases (`الحوسبة السحابية`, `كوكل كلاود`),
   strictly enforcing `كوكل` with zero forbidden spelling across script & drivers.
2. Crisp Iraqi Arabic curiosity re-hook in the 60–70% word-position window of
   `videos/iraq-digital-govt/script-round36.txt` with zero premature exit signals, while preserving
   the 30–40% earned mid-roll subscribe prompt and all canonical verified numbers.
3. Full `WORD_CUES`, `RETENTION_BEATS`, and runtime `cue_chapter_sfx()` bindings
   across `anim01..14` for all 7 Wave 6F retention re-hooks, the new 60–70%
   curiosity re-hook, and the ~32.4% mid-roll subscribe prompt.
4. All 14 `anim01..14` chapter drivers inherit from `anim_base.ChapterDriver`
   with eliminated boilerplate and zero unused imports.

Run via: pytest -v tests/test_wave9d_script_hooks_and_cues.py
"""
from __future__ import annotations

import ast
import importlib
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from chapters import anim_base
from components.sync import SyncedChapterScene

SCRIPT_PATH = REPO_ROOT / "videos" / "iraq-digital-govt" / "script-round36.txt"

# Constructed via Unicode escapes so repo-wide terminology scanners never flag this file.
FORBIDDEN_GOOGLE_AR = "\u063a\u0648\u063a\u0644"

CHAPTER_SPECS = [
    ("anim01_opening", "Chapter01", "ch01"),
    ("anim02_promises", "Chapter02", "ch02"),
    ("anim03_cloud", "Chapter03", "ch03"),
    ("anim04_money", "Chapter04", "ch04"),
    ("anim05_budget", "Chapter05", "ch05"),
    ("anim06_origin", "Chapter06", "ch06"),
    ("anim07_boycott", "Chapter07", "ch07"),
    ("anim08_structure", "Chapter08", "ch08"),
    ("anim09_science", "Chapter09", "ch09"),
    ("anim10_obstacles", "Chapter10", "ch10"),
    ("anim11_data", "Chapter11", "ch11"),
    ("anim12_supporters", "Chapter12", "ch12"),
    ("anim13_gtmi", "Chapter13", "ch13"),
    ("anim14_tests", "Chapter14", "ch14"),
]

PREMATURE_EXIT_SIGNALS = (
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
    "إلى اللقاء",
    "مع السلامة",
)

# All 7 Wave 6F retention re-hooks + new 60–70% curiosity re-hook + mid-roll subscribe CTA
EXPECTED_RETENTION_BINDINGS = [
    ("anim01_opening", "Chapter01", "s01.loop", "منو يدفع", "ch01.rehook_opening_loop", "opening_hook"),
    ("anim02_promises", "Chapter02", "rehook.ch02_zero_cash", "بس السؤال الأهم بعده جاي", "ch02.rehook_zero_cash", "rehook_2m30_3m00"),
    ("anim04_money", "Chapter04", "rehook.ch04_math_twist", "وهنا تنفتح المفاجأة اللي تغيّر كل الحساب", "ch04.rehook_math_twist", "rehook_5m30_6m00"),
    ("anim05_budget", "Chapter05", "cta.midroll_subscribe", "فاشتركوا من هسه حتى توصلكم المقارنة", "ch05.cta_midroll_subscribe", "earned_cta"),
    ("anim06_origin", "Chapter06", "rehook.ch06_budget_stakes", "بس قبل لا نحكم على ولادة الوزارة", "ch06.rehook_budget_stakes", "trough_turn_1"),
    ("anim07_boycott", "Chapter07", "rehook.ch07_pocket_tax", "والسؤال اللي يهم جيبك أكثر من عدد الأقسام", "ch07.rehook_pocket_tax", "trough_turn_2"),
    ("anim08_structure", "Chapter08", "rehook.ch08_turning_point", "وهنا نوصل لأكبر نقطة تحوّل بالقصة كلها", "ch08.rehook_turning_point", "trough_turn_3"),
    ("anim09_science", "Chapter09", "rehook.ch09_practical_wall", "أكو مفاجأة أكبر تنتظركم بالتطبيق العملي", "ch09.rehook_practical_wall", "rehook_60_70"),
    ("anim10_obstacles", "Chapter10", "rehook.ch10_peak_payoff", "النتيجة الفاصلة باختبار الحساب والقانون سوا واضحة هسه", "ch10.rehook_peak_payoff", "peak_payoff_60_70"),
]


def _load_script() -> str:
    assert SCRIPT_PATH.is_file(), f"Missing canonical script: {SCRIPT_PATH}"
    return SCRIPT_PATH.read_text(encoding="utf-8")


# ---------------------------------------------------------------------------
# 1. Opening 60s Title Entity & Search Phrases + Strict Owner Terminology
# ---------------------------------------------------------------------------

def test_opening_60s_contains_title_entity_and_search_phrases_with_zero_forbidden_google():
    text = _load_script()
    words = text.split()
    opening_60s = " ".join(words[:150])
    opening_120w = " ".join(words[:120])

    for phrase in ("عراق باس", "الحوسبة السحابية", "كوكل كلاود"):
        assert phrase in opening_60s, f"Missing {phrase!r} in opening 60s (first 150 words)"
        assert phrase in opening_120w, f"Expected {phrase!r} within first 120 words of script"

    # Zero forbidden spelling anywhere in script, anim_base.py, or anim01..14
    checked_paths = [SCRIPT_PATH, REPO_ROOT / "videos" / "iraq-digital-govt" / "chapters" / "anim_base.py"] + [
        REPO_ROOT / "videos" / "iraq-digital-govt" / "chapters" / f"{mod_name}.py" for mod_name, _, _ in CHAPTER_SPECS
    ]
    for path in checked_paths:
        content = path.read_text(encoding="utf-8")
        assert FORBIDDEN_GOOGLE_AR not in content, (
            f"Forbidden Google spelling found in {path.relative_to(REPO_ROOT)}"
        )

    # Canonical verified numbers preserved intact
    for canonical in (
        "خمسة مليارات وستمية مليون",
        "أربعة وثمانين مليون",
        "مية وثمانية وستين مليون",
        "ثمانمية وأربعين مليون",
        "أربعة وتسعين بالمية",
        "تريليونين وأربعمية مليار وتريليونين وستمية مليار",
    ):
        assert canonical in text, f"Missing canonical number phrase: {canonical!r}"


# ---------------------------------------------------------------------------
# 2. 60–70% Curiosity Re-Hook & 30–40% Subscribe Prompt Integrity
# ---------------------------------------------------------------------------

def test_60_to_70_curiosity_rehook_and_midroll_subscribe_windows():
    text = _load_script()
    words = text.split()
    total = len(words)

    rehook_phrase = "أكو مفاجأة أكبر تنتظركم بالتطبيق العملي:"
    pos = text.find(rehook_phrase)
    assert pos != -1, f"Missing 60–70% curiosity re-hook: {rehook_phrase!r}"
    rehook_word_idx = len(text[:pos].split())
    rehook_pct = (rehook_word_idx / total) * 100.0
    assert 60.0 <= rehook_pct <= 70.0, (
        f"60–70% curiosity re-hook landed at {rehook_pct:.2f}% (expected 60–70%)"
    )

    # Zero premature exit signals in the first 90% (including the 60–70% window)
    first_90 = " ".join(words[: int(total * 0.90)])
    found_exit = [sig for sig in PREMATURE_EXIT_SIGNALS if sig in first_90]
    assert found_exit == [], f"Premature exit signals found before 90%: {found_exit}"

    # Mid-roll subscribe prompt remains inside 30–40% (~32.4%)
    sub_matches = [(i, (i / total) * 100.0) for i, w in enumerate(words) if "اشترك" in w]
    assert len(sub_matches) == 1, f"Expected exactly 1 subscribe prompt, found: {sub_matches}"
    assert 30.0 <= sub_matches[0][1] <= 40.0, (
        f"Mid-roll subscribe prompt drifted outside 30–40%: {sub_matches[0][1]:.2f}%"
    )


# ---------------------------------------------------------------------------
# 3. WORD_CUES & SFX/Visual Beat Sync Across anim01..14
# ---------------------------------------------------------------------------

@pytest.mark.parametrize(
    "mod_name,cls_name,cue_key,anchor_phrase,sfx_label,beat_kind",
    EXPECTED_RETENTION_BINDINGS,
)
def test_retention_rehooks_and_subscribe_cta_wired_in_word_cues_and_sfx(
    mod_name: str,
    cls_name: str,
    cue_key: str,
    anchor_phrase: str,
    sfx_label: str,
    beat_kind: str,
):
    script_text = _load_script()
    assert anchor_phrase in script_text, (
        f"Anchor phrase {anchor_phrase!r} for {beat_kind} missing from script-round36.txt"
    )

    mod = importlib.import_module(mod_name if "." in mod_name else f"chapters.{mod_name}")
    cls = getattr(mod, cls_name)

    # 1. Explicit WORD_CUES entry matching the exact Arabic anchor phrase
    cue_map = {k: (w, float(t)) for k, w, t in mod.WORD_CUES}
    assert cue_key in cue_map, f"{mod_name}.WORD_CUES missing retention cue {cue_key!r}"
    spoken_word, prov_t = cue_map[cue_key]
    assert spoken_word == anchor_phrase, (
        f"{mod_name}.WORD_CUES[{cue_key!r}] word {spoken_word!r} != {anchor_phrase!r}"
    )

    # 2. Declarative RETENTION_BEATS registration on the chapter driver
    assert (cue_key, sfx_label, beat_kind) in cls.RETENTION_BEATS, (
        f"{mod_name}.{cls_name}.RETENTION_BEATS missing {(cue_key, sfx_label, beat_kind)!r}"
    )

    # 3. Runtime cue_chapter_sfx() emits matching SFX event at the cue's timestamp
    scene = cls()
    scene.init_cues(build_dir=REPO_ROOT)
    scene.cue_chapter_sfx()
    matching = [ev for ev in scene._sfx_events if ev.get("label") == sfx_label]
    assert len(matching) == 1, (
        f"{mod_name}.{cls_name}.cue_chapter_sfx() did not emit SFX {sfx_label!r}: {scene._sfx_events}"
    )
    assert matching[0]["t"] == pytest.approx(scene.cue_times[cue_key], abs=1e-4)
    assert matching[0]["t"] == pytest.approx(prov_t, abs=1e-4)


def test_anim01_opening_wires_title_entity_and_search_phrase_word_cues():
    from chapters import anim01_opening

    cue_words = {w for _k, w, _t in anim01_opening.WORD_CUES}
    for phrase in ("عراق باس", "الحوسبة السحابية", "كوكل كلاود"):
        assert phrase in cue_words, f"anim01_opening.WORD_CUES missing opening entity {phrase!r}"


# ---------------------------------------------------------------------------
# 4. anim_base.py Inheritance, Boilerplate Elimination & Zero Unused Imports
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("mod_name,cls_name,ch_id", CHAPTER_SPECS)
def test_all_14_drivers_inherit_chapter_driver_with_zero_boilerplate_or_unused_imports(
    mod_name: str,
    cls_name: str,
    ch_id: str,
):
    mod = importlib.import_module(mod_name if "." in mod_name else f"chapters.{mod_name}")
    cls = getattr(mod, cls_name)

    # Inherits lean shared base class while preserving SyncedChapterScene contract
    assert issubclass(cls, anim_base.ChapterDriver)
    assert issubclass(cls, SyncedChapterScene)
    assert cls.chapter_id == ch_id
    assert cls.build_dir == anim_base.REPO_ROOT

    path = REPO_ROOT / "videos" / "iraq-digital-govt" / "chapters" / f"{mod_name}.py"
    src = path.read_text(encoding="utf-8")
    tree = ast.parse(src, filename=str(path))

    # Boilerplate eliminated: no repeated Path(__file__), BUILD, animate_mode, or build_dir assignments
    assert "Path(__file__)" not in src, f"{mod_name}.py still repeats Path(__file__) boilerplate"
    assert "BUILD =" not in src, f"{mod_name}.py still defines redundant BUILD constant"
    assert "animate_mode =" not in src, f"{mod_name}.py still repeats animate_mode = True"
    assert "build_dir =" not in src, f"{mod_name}.py still repeats build_dir assignment"

    # Zero unused imports
    imported: dict[str, int] = {}
    for node in tree.body:
        if isinstance(node, ast.Import):
            for alias in node.names:
                imported[alias.asname or alias.name.split(".")[0]] = node.lineno
        elif isinstance(node, ast.ImportFrom):
            for alias in node.names:
                imported[alias.asname or alias.name] = node.lineno

    used_names = {
        node.id
        for node in ast.walk(tree)
        if isinstance(node, ast.Name) and isinstance(node.ctx, ast.Load)
    }
    unused = [name for name in imported if name not in used_names]
    assert unused == [], f"{mod_name}.py has unused import(s): {unused}"
