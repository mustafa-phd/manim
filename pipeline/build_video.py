#!/usr/bin/env python3
"""Unified build, preflight, alignment handoff, parallel/resumable chapter render,
captioning, assembly, and smoke-render CLI for the 14-chapter institutional Arabic
Manim pipeline.

Targets:
  python3 pipeline/build_video.py --preflight                    # Environment & asset preflight gate
  python3 pipeline/build_video.py --align words.json             # Forced-alignment ledger + per-chapter ASR cues
  python3 pipeline/build_video.py --captions                     # Arabic SRT + WebVTT (Netflix Arabic rules)
  python3 pipeline/build_video.py --smoke                        # Fast 720p smoke stills for modified shots only
  python3 pipeline/build_video.py --smoke --shots S02NoLaw       # Smoke still for specific shot(s) only
  python3 pipeline/build_video.py --smoke --all-smoke            # All default representative smoke stills
  python3 pipeline/build_video.py --preview --modified-only      # 720p30 preview for modified shots only
  python3 pipeline/build_video.py --draft --workers 4 --resume   # Fast 480p15 draft preview
  python3 pipeline/build_video.py --preview --workers 4 --resume # Parallel resumable 720p30 14-chapter build
  python3 pipeline/build_video.py --master --workers 4 --resume  # Parallel resumable 4K60 14-chapter master
  python3 pipeline/build_video.py --chapter 1 --preview          # Single chapter render
  python3 pipeline/build_video.py --short-all                    # Batch export all 5 cataloged Shorts + isolated captions
  python3 pipeline/build_video.py --dubbing-stems --voice v.wav --out deliver/dubbing_stems
  python3 pipeline/build_video.py --package                      # Full release bundle with chapters, metadata & sources
"""
from __future__ import annotations

import argparse
import ast
import concurrent.futures
import hashlib
import importlib
import inspect
import json
import logging
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from collections.abc import Callable, Iterable, Sequence
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
EPISODE_REL = "videos/iraq-digital-govt"
EPISODE_DIR = REPO_ROOT / "videos" / "iraq-digital-govt"
for _p in (str(EPISODE_DIR), str(REPO_ROOT)):
    if _p not in sys.path:
        sys.path.insert(0, _p)
SCRIPT_PATH = EPISODE_DIR / "script-round36.txt"
BUILD_DIR = REPO_ROOT / "build"
DELIVER_DIR = REPO_ROOT / "deliver"
MEDIA_DIR = REPO_ROOT / "media"
MANIFEST_PATH = REPO_ROOT / "assets" / "media_manifest.json"
LOGO_PNG_PATH = REPO_ROOT / "assets" / "brand" / "logo_nobg.png"
DEFAULT_STATE_PATH = BUILD_DIR / "chapter_build_state.json"

CANONICAL_FONT = "Noto Kufi Arabic"
MIN_PYTHON = (3, 11)
ALIGNMENT_ENV_VAR = "MANIM_ALIGNMENT_JSON"

# Explicit timeout constants (seconds) — 100% of subprocess calls enforce timeout=
DEFAULT_GIT_TIMEOUT = 30
DEFAULT_PREFLIGHT_TIMEOUT = 15
DEFAULT_FFPROBE_TIMEOUT = 30
DEFAULT_FFMPEG_TIMEOUT = 600
DEFAULT_SHOT_RENDER_TIMEOUT = 300
DEFAULT_CHAPTER_RENDER_TIMEOUT = 900
DEFAULT_PACKAGE_TIMEOUT = 300

SHORTS_SCENE_FILE = EPISODE_DIR / "shorts" / "scene.py"
DEFAULT_SHORT_SCENE = "IraqTrillionShortScene"
LOCALIZATION_SCRIPT = REPO_ROOT / "pipeline" / "localization_and_publish.py"

DEFAULT_SMOKE_TARGETS = [
    (f"{EPISODE_REL}/chapters/shots01_opening.py", "S01Hook", "smoke_S01Hook.png"),
    (f"{EPISODE_REL}/chapters/shots01_opening.py", "S02NoLaw", "smoke_S02NoLaw.png"),
    (f"{EPISODE_REL}/chapters/shots13_gtmi.py", "S105Engagement25", "smoke_S105Engagement25.png"),
]

CHAPTERS = [
    (1, f"{EPISODE_REL}/chapters/anim01_opening.py", "Chapter01", "الافتتاح: الوعد والقانون والضرائب"),
    (2, f"{EPISODE_REL}/chapters/anim02_promises.py", "Chapter02", "وعود المواطن: عراق باس، بوابة أور، صفر نقد"),
    (3, f"{EPISODE_REL}/chapters/anim03_cloud.py", "Chapter03", "السحابة العراقية: تطوير أم تكرار؟"),
    (4, f"{EPISODE_REL}/chapters/anim04_money.py", "Chapter04", "حسابات التجارة الإلكترونية وضرائب التطبيقات"),
    (5, f"{EPISODE_REL}/chapters/anim05_budget.py", "Chapter05", "المقارنة بموازنة الدولة الفعلية 2025"),
    (6, f"{EPISODE_REL}/chapters/anim06_origin.py", "Chapter06", "كيف ومتى وُلدت الوزارة؟ السيرة والروايتان"),
    (7, f"{EPISODE_REL}/chapters/anim07_boycott.py", "Chapter07", "جلسة التصويت والمقاطعة وكلفة التشكيلات"),
    (8, f"{EPISODE_REL}/chapters/anim08_structure.py", "Chapter08", "هيكل الوزارة وقرار 590 واختفاء العلوم والتكنولوجيا"),
    (9, f"{EPISODE_REL}/chapters/anim09_science.py", "Chapter09", "أزمة هيئة البحث العلمي والطعن بالمحكمة الاتحادية"),
    (10, f"{EPISODE_REL}/chapters/anim10_obstacles.py", "Chapter10", "عقبات الواقع وصراع الصلاحيات والسيادة الرقمية"),
    (11, f"{EPISODE_REL}/chapters/anim11_data.py", "Chapter11", "أمن البيانات الحساسة وغياب قانون حماية البيانات"),
    (12, f"{EPISODE_REL}/chapters/anim12_supporters.py", "Chapter12", "حجة مؤيدي الوزارة وحدودها العملية"),
    (13, f"{EPISODE_REL}/chapters/anim13_gtmi.py", "Chapter13", "مؤشر البنك الدولي GTMI 2025 ومقارنة السعودية والأردن"),
    (14, f"{EPISODE_REL}/chapters/anim14_tests.py", "Chapter14", "الاختبارات الثلاثة العملية والخلاصة"),
]

CHAPTER_SHOT_DEPS = {
    1: (f"{EPISODE_REL}/chapters/shots01_opening.py",),
    2: (f"{EPISODE_REL}/chapters/shots02_promises.py",),
    3: (f"{EPISODE_REL}/chapters/shots03_cloud.py",),
    4: (f"{EPISODE_REL}/chapters/shots04_money.py",),
    5: (f"{EPISODE_REL}/chapters/shots05_budget.py", f"{EPISODE_REL}/chapters/shots04_money.py"),
    6: (f"{EPISODE_REL}/chapters/shots06_origin.py",),
    7: (f"{EPISODE_REL}/chapters/shots07_boycott.py",),
    8: (f"{EPISODE_REL}/chapters/shots08_structure.py",),
    9: (f"{EPISODE_REL}/chapters/shots09_science.py",),
    10: (f"{EPISODE_REL}/chapters/shots10_obstacles.py",),
    11: (f"{EPISODE_REL}/chapters/shots11_data.py",),
    12: (f"{EPISODE_REL}/chapters/shots12_supporters.py",),
    13: (f"{EPISODE_REL}/chapters/shots13_gtmi.py",),
    14: (f"{EPISODE_REL}/chapters/shots14_tests.py",),
}

from pipeline import audio_master


class PreflightError(RuntimeError):
    """Raised when environment/asset preflight validation fails before a build."""

    def __init__(self, report: dict[str, Any]):
        self.report = report
        failed = [c["name"] for c in report.get("checks", []) if c.get("required") and not c.get("ok")]
        super().__init__(f"Preflight failed ({len(failed)} check(s)): {', '.join(failed)}")


class ChapterBuildError(RuntimeError):
    """Raised when one or more chapter renders fail during sequential or parallel execution."""

    def __init__(self, failures: dict[int, str]):
        self.failures = dict(failures)
        summary = "; ".join(f"Chapter{n:02d}: {msg}" for n, msg in sorted(self.failures.items()))
        super().__init__(f"{len(self.failures)} chapter render(s) failed: {summary}")


class BatchBuildError(RuntimeError):
    """Raised when one or more batch render items fail during parallel execution."""

    def __init__(self, failures: dict[str, str]):
        self.failures = dict(failures)
        summary = "; ".join(f"{k}: {msg}" for k, msg in sorted(self.failures.items()))
        super().__init__(f"{len(self.failures)} batch render(s) failed: {summary}")


def _run_batch_parallel(
    items: Sequence[Any],
    worker_fn: Callable[[Any], Any],
    *,
    workers: int = 1,
    key_fn: Callable[[Any], str] | None = None,
) -> list[Any]:
    """Execute `worker_fn` across `items` sequentially when `workers == 1` or in a
    bounded `ThreadPoolExecutor` when `workers > 1`, returning results in exact input
    order and aggregating parallel failures deterministically in `BatchBuildError`."""
    if workers < 1:
        raise ValueError(f"workers must be >= 1, got {workers}")
    item_list = list(items)
    if not item_list:
        return []
    if workers == 1:
        return [worker_fn(item) for item in item_list]

    pool_workers = min(int(workers), len(item_list))
    results_by_idx: dict[int, Any] = {}
    failures: dict[str, str] = {}
    with concurrent.futures.ThreadPoolExecutor(max_workers=pool_workers) as pool:
        fut_map = {
            pool.submit(worker_fn, item): (idx, item)
            for idx, item in enumerate(item_list)
        }
        for fut in concurrent.futures.as_completed(fut_map):
            idx, item = fut_map[fut]
            try:
                results_by_idx[idx] = fut.result()
            except Exception as exc:
                err_key = key_fn(item) if key_fn is not None else str(idx)
                failures[err_key] = str(exc)

    if failures:
        raise BatchBuildError(failures)
    return [results_by_idx[i] for i in range(len(item_list))]


# ---------------------------------------------------------------------------
# Atomic File & State Persistence Helpers
# ---------------------------------------------------------------------------

def _atomic_write_text(path: str | Path, content: str, encoding: str = "utf-8") -> Path:
    dest = Path(path)
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding=encoding,
            dir=str(dest.parent),
            prefix=f".{dest.name}.",
            suffix=".tmp",
            delete=False,
        ) as fh:
            fh.write(content)
            fh.flush()
            os.fsync(fh.fileno())
            tmp_path = Path(fh.name)
        os.replace(tmp_path, dest)
        tmp_path = None
    finally:
        if tmp_path is not None:
            tmp_path.unlink(missing_ok=True)
    return dest


def _atomic_copy_file(src: str | Path, dst: str | Path) -> Path:
    src_p = Path(src)
    dst_p = Path(dst)
    if src_p.resolve() == dst_p.resolve():
        return dst_p
    dst_p.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="wb",
            dir=str(dst_p.parent),
            prefix=f".{dst_p.name}.",
            suffix=".tmp",
            delete=False,
        ) as fh:
            shutil.copyfileobj(src_p.open("rb"), fh)
            fh.flush()
            os.fsync(fh.fileno())
            tmp_path = Path(fh.name)
        os.replace(tmp_path, dst_p)
        tmp_path = None
    finally:
        if tmp_path is not None:
            tmp_path.unlink(missing_ok=True)
    return dst_p


# ---------------------------------------------------------------------------
# Environment & Asset Preflight Gate
# ---------------------------------------------------------------------------

def _default_import(name: str) -> Any:
    mod = importlib.import_module(name)
    if name == "manim" and getattr(mod, "__file__", None) is None and not hasattr(mod, "Scene"):
        raise ImportError("manim package is not installed (only a namespace directory was found)")
    return mod


def _default_preflight_run(cmd: list[str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        cmd,
        capture_output=True,
        text=True,
        check=False,
        timeout=DEFAULT_PREFLIGHT_TIMEOUT,
    )


def run_preflight(
    *,
    repo_root: str | Path = REPO_ROOT,
    which_fn: Callable[[str], str | None] = shutil.which,
    import_fn: Callable[[str], Any] = _default_import,
    run_fn: Callable[[list[str]], Any] = _default_preflight_run,
    version_info: tuple[int, ...] | None = None,
) -> dict[str, Any]:
    """Validate Python version, Manim availability, ffmpeg/ffprobe, Noto Kufi Arabic
    font, WCAG 2.2 AA palette gate, canonical script, asset manifest, and brand logo."""
    root = Path(repo_root)
    vinfo = tuple(version_info if version_info is not None else sys.version_info[:3])
    py_ver = ".".join(str(x) for x in vinfo[:3])
    checks: list[dict[str, Any]] = []

    # 1. Python version >= 3.11
    py_ok = vinfo[:2] >= MIN_PYTHON
    checks.append({
        "name": "python_version",
        "required": True,
        "ok": py_ok,
        "detail": f"Python {py_ver} (minimum {MIN_PYTHON[0]}.{MIN_PYTHON[1]})",
        "fix": "" if py_ok else f"Install Python {MIN_PYTHON[0]}.{MIN_PYTHON[1]}+ and recreate your environment",
    })

    # 2. Manim availability
    try:
        manim_mod = import_fn("manim")
        ver = getattr(manim_mod, "__version__", "installed")
        checks.append({
            "name": "package:manim",
            "required": True,
            "ok": True,
            "detail": f"manim ({ver})",
            "fix": "",
        })
    except Exception as exc:
        checks.append({
            "name": "package:manim",
            "required": True,
            "ok": False,
            "detail": f"missing ({exc})",
            "fix": 'pip install "manim>=0.22.0,<0.23.0"',
        })

    # 3. ffmpeg & ffprobe binaries
    for binary in ("ffmpeg", "ffprobe"):
        found = which_fn(binary)
        checks.append({
            "name": f"binary:{binary}",
            "required": True,
            "ok": bool(found),
            "detail": found if found else f"{binary} not found on PATH",
            "fix": "" if found else "sudo apt-get install -y ffmpeg",
        })

    # 4. Strict Noto Kufi Arabic font availability (Regular + Bold)
    fc_bin = which_fn("fc-list")
    if not fc_bin:
        checks.append({
            "name": "font:Noto Kufi Arabic",
            "required": True,
            "ok": False,
            "detail": "fc-list not found on PATH; cannot verify Noto Kufi Arabic",
            "fix": "sudo apt-get install -y fontconfig fonts-noto-core && fc-cache -fv",
        })
    else:
        proc = run_fn(["fc-list", ":", "family", "style"])
        stdout = getattr(proc, "stdout", "") or ""
        matching = [ln for ln in stdout.splitlines() if CANONICAL_FONT.lower() in ln.lower()]
        has_bold = any(re.search(r"style=.*\bBold\b", ln) for ln in matching)
        if not matching:
            checks.append({
                "name": "font:Noto Kufi Arabic",
                "required": True,
                "ok": False,
                "detail": f"{CANONICAL_FONT!r} not found in fontconfig",
                "fix": "sudo apt-get install -y fonts-noto-core && fc-cache -fv",
            })
        elif not has_bold:
            checks.append({
                "name": "font:Noto Kufi Arabic",
                "required": True,
                "ok": False,
                "detail": f"{CANONICAL_FONT!r} installed, but Bold weight is missing",
                "fix": "sudo apt-get install -y fonts-noto-core && fc-cache -fv",
            })
        else:
            checks.append({
                "name": "font:Noto Kufi Arabic",
                "required": True,
                "ok": True,
                "detail": f"{CANONICAL_FONT} installed with Bold weight ({len(matching)} faces)",
                "fix": "",
            })

    # 5. WCAG 2.2 AA palette gate
    try:
        theme_mod = import_fn("pipeline.theme")
        pairs = theme_mod.validate_all_wcag_pairs()
        checks.append({
            "name": "theme:wcag_palette",
            "required": True,
            "ok": True,
            "detail": f"WCAG 2.2 AA gate passed ({len(pairs)} pairs verified)",
            "fix": "",
        })
    except Exception as exc:
        checks.append({
            "name": "theme:wcag_palette",
            "required": True,
            "ok": False,
            "detail": str(exc),
            "fix": "Run `python3 pipeline/theme.py` and fix failing WCAG 2.2 AA color tokens",
        })

    # 6. Canonical script (videos/iraq-digital-govt/script-round36.txt)
    script_file = root / "videos" / "iraq-digital-govt" / "script-round36.txt"
    if not script_file.is_file():
        script_file = root / "video" / "script-round36.txt"
    if script_file.is_file() and script_file.stat().st_size > 0:
        line_count = len([ln for ln in script_file.read_text(encoding="utf-8").splitlines() if ln.strip()])
        checks.append({
            "name": "script:canonical",
            "required": True,
            "ok": True,
            "detail": f"{script_file.relative_to(root)} ({line_count} non-empty paragraphs)",
            "fix": "",
        })
    else:
        checks.append({
            "name": "script:canonical",
            "required": True,
            "ok": False,
            "detail": f"Missing or empty canonical script: {script_file}",
            "fix": "Restore videos/iraq-digital-govt/script-round36.txt before building",
        })

    # 7. Asset manifest integrity (assets/media_manifest.json)
    manifest_file = root / "assets" / "media_manifest.json"
    if not manifest_file.is_file():
        checks.append({
            "name": "manifest:assets",
            "required": True,
            "ok": False,
            "detail": f"Missing asset manifest: {manifest_file}",
            "fix": "Run `python3 pipeline/media_selector.py --resolve --offline --write-manifest`",
        })
    else:
        try:
            manifest_data = json.loads(manifest_file.read_text(encoding="utf-8"))
            if not isinstance(manifest_data, list) or not manifest_data:
                raise ValueError("manifest must be a non-empty JSON array")
            bad_entries = [i for i, e in enumerate(manifest_data) if not isinstance(e, dict) or not e.get("path")]
            if bad_entries:
                raise ValueError(f"{len(bad_entries)} manifest entries missing 'path'")
            checks.append({
                "name": "manifest:assets",
                "required": True,
                "ok": True,
                "detail": f"assets/media_manifest.json valid ({len(manifest_data)} entries)",
                "fix": "",
            })
        except Exception as exc:
            checks.append({
                "name": "manifest:assets",
                "required": True,
                "ok": False,
                "detail": f"Malformed asset manifest: {exc}",
                "fix": "Regenerate via `python3 pipeline/media_selector.py --resolve --offline --write-manifest`",
            })

    # 8. Persistent brand logo (assets/brand/logo_nobg.png)
    logo_file = root / "assets" / "brand" / "logo_nobg.png"
    logo_ok = logo_file.is_file() and logo_file.stat().st_size > 0
    checks.append({
        "name": "brand:logo",
        "required": True,
        "ok": logo_ok,
        "detail": "assets/brand/logo_nobg.png present" if logo_ok else f"Missing persistent logo: {logo_file}",
        "fix": "" if logo_ok else "Restore assets/brand/logo_nobg.png",
    })

    required_failures = [c for c in checks if c["required"] and not c["ok"]]
    return {
        "status": "PASS" if not required_failures else "FAIL",
        "python": py_ver,
        "summary": {
            "total": len(checks),
            "passed": sum(1 for c in checks if c["ok"]),
            "required_failures": len(required_failures),
        },
        "checks": checks,
    }


def format_preflight_report(report: dict[str, Any]) -> str:
    lines = [f"[build_video] Preflight: {report['status']} (Python {report['python']})"]
    for chk in report["checks"]:
        tag = "PASS" if chk["ok"] else "FAIL"
        lines.append(f"  [{tag}] {chk['name']:24s} {chk['detail']}")
        if not chk["ok"] and chk.get("fix"):
            lines.append(f"         -> Fix: {chk['fix']}")
    s = report["summary"]
    lines.append(f"Summary: {s['passed']}/{s['total']} passed, {s['required_failures']} required failures.")
    return "\n".join(lines)


def ensure_preflight(repo_root: str | Path = REPO_ROOT) -> dict[str, Any]:
    """Run environment preflight and raise `PreflightError` if any required check fails."""
    report = run_preflight(repo_root=repo_root)
    if report["status"] != "PASS":
        raise PreflightError(report)
    return report


# ---------------------------------------------------------------------------
# Audio Alignment Handoff (audio_master -> build_video -> components.sync)
# ---------------------------------------------------------------------------

def build_chapter_alignment_manifest(
    words_path: str | Path,
    out_dir: str | Path = BUILD_DIR,
    script_path: str | Path = SCRIPT_PATH,
    audio_duration: float | None = None,
) -> tuple[dict[str, Any], Path, Path]:
    """Align voiceover word timestamps to the canonical script AND generate verified
    per-chapter ASR cue JSONs (`cues-chXX-asr.json`) plus unified `alignment-manifest.json`
    for deterministic frame-locked handoff into `SyncedChapterScene`."""
    from components.cues import align_chapters_word_cues, compute_chapter_crossfade_schedule

    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    ledger, ledger_path = audio_master.align_voiceover_cues(
        words_path,
        script_path=script_path,
        audio_duration=audio_duration,
        out_ledger=out_dir / "ledger.json",
    )
    words = audio_master.align_mod.load_words(words_path)

    chapter_word_cues: dict[str, list] = {}
    for ch_num, anim_fname, _cls_name, _title in CHAPTERS:
        ch_id = f"ch{ch_num:02d}"
        mod = importlib.import_module(f"chapters.{Path(anim_fname).stem}")
        chapter_word_cues[ch_id] = list(getattr(mod, "WORD_CUES", ()))

    # Monotonic cross-chapter alignment cursor: repeated Arabic words never jump backward
    chapters_payload = align_chapters_word_cues(chapter_word_cues, words)
    chapter_durations: dict[str, float] = {}
    ordered_ids = list(chapters_payload.keys())
    total_audio_dur = float(ledger.get("audio_duration") or 0.0)
    for idx, ch_id in enumerate(ordered_ids):
        aligned = chapters_payload[ch_id]
        _atomic_write_text(
            out_dir / f"cues-{ch_id}-asr.json",
            json.dumps(aligned, ensure_ascii=False, indent=2),
        )
        starts = [float(v["start"]) for v in aligned.values() if isinstance(v, dict) and "start" in v]
        ends = [float(v.get("end", v["start"])) for v in aligned.values() if isinstance(v, dict) and "start" in v]
        ch_start = min(starts) if starts else 0.0
        if idx + 1 < len(ordered_ids):
            next_aligned = chapters_payload[ordered_ids[idx + 1]]
            next_starts = [
                float(v["start"]) for v in next_aligned.values() if isinstance(v, dict) and "start" in v
            ]
            ch_end = min(next_starts) if next_starts else (max(ends) if ends else ch_start)
        else:
            ch_end = max(total_audio_dur, max(ends) if ends else ch_start)
        chapter_durations[ch_id] = max(0.0, ch_end - ch_start)

    chapter_timings = compute_chapter_crossfade_schedule(chapter_durations)
    manifest = {
        "source_words": str(Path(words_path).resolve()),
        "audio_duration": ledger["audio_duration"],
        "monotonic_cross_chapter": True,
        "chapters": chapters_payload,
        "chapter_timings": chapter_timings,
    }
    manifest_path = _atomic_write_text(
        out_dir / "alignment-manifest.json",
        json.dumps(manifest, ensure_ascii=False, indent=2),
    )
    return manifest, manifest_path, ledger_path


# ---------------------------------------------------------------------------
# Captions & Chapter Rendering (Resumable + Parallel + Explicit Timeouts)
# ---------------------------------------------------------------------------

def generate_captions(script_path=SCRIPT_PATH, out_dir=DELIVER_DIR, wps=2.35):
    """Build Arabic SRT and WebVTT captions from video/script-round36.txt
    strictly complying with Netflix Arabic Timed Text rules (<=42 CPL, <=2 lines,
    <=20 CPS, 0.833-7.0s duration, >=2-frame gap, no trailing function word)."""
    return audio_master.generate_captions_for_profile(
        script_path=script_path, out_dir=out_dir, stem="captions",
        max_cpl=42, max_cps=20.0, wps=wps, max_sec=None, para_pause=0.65,
    )


def _ensure_repo_root_import_order() -> None:
    """Ensure repo root takes precedence over template/scripts so root `arabic_text.py` resolves."""
    repo_root_str = str(REPO_ROOT)
    if repo_root_str in sys.path:
        sys.path.remove(repo_root_str)
    sys.path.insert(0, repo_root_str)
    if "arabic_text" in sys.modules:
        loaded_file = Path(getattr(sys.modules["arabic_text"], "__file__", "") or "")
        if loaded_file.parent != REPO_ROOT:
            del sys.modules["arabic_text"]


_ensure_repo_root_importable = _ensure_repo_root_import_order


def resolve_short_entry(scene_or_slug: str = DEFAULT_SHORT_SCENE) -> tuple[str, str, type]:
    """Resolve a Short by catalog slug, `short_id`, or exact class name via `shorts.scene`.

    Returns `(slug, scene_class_name, scene_cls)`.
    """
    _ensure_repo_root_import_order()
    from shorts.scene import SHORTS_CATALOG, get_short_scene

    scene_cls = get_short_scene(scene_or_slug)
    for slug, entry in SHORTS_CATALOG.items():
        if entry.scene_cls is scene_cls:
            return slug, scene_cls.__name__, scene_cls
    return scene_cls.__name__.lower(), scene_cls.__name__, scene_cls


def resolve_short_scene_name(scene_or_slug: str = DEFAULT_SHORT_SCENE) -> tuple[str, str]:
    """Resolve a `SHORTS_CATALOG` slug, `short_id`, or exact scene class name to `(slug, class_name)`."""
    slug, cls_name, _scene_cls = resolve_short_entry(scene_or_slug)
    return slug, cls_name


def generate_short_captions(
    scene_name: str = DEFAULT_SHORT_SCENE,
    out_dir: str | Path = DELIVER_DIR,
    language: str = "ar",
    max_cpl: int = 28,
    max_cps: float = 20.0,
    isolated: bool | None = None,
):
    """Export scene-bound Shorts SRT & WebVTT captions headlessly from `shorts/scene.py`.

    Resolves `scene_name` by catalog slug, `short_id`, or class name without instantiating a
    Manim renderer, writes per-Short isolated files `captions_short_<slug>.<lang>.{srt,vtt}`
    (and keeps backward-compatible `captions_short.<lang>.{srt,vtt}` in sync for default
    Short 1 `IraqTrillionShortScene` or when `isolated=False`), and validates both files using
    `shorts.captions.validate_webvtt()` and `template/scripts/captions.py`.
    """
    import importlib.util

    _ensure_repo_root_import_order()
    from shorts.captions import validate_webvtt

    slug, cls_name, scene_cls = resolve_short_entry(scene_name)
    cues = scene_cls.build_caption_cues(max_cpl=max_cpl)
    srt_text = scene_cls.export_captions_srt()
    vtt_text = scene_cls.export_captions_vtt(language=language)

    out_path = Path(out_dir)
    out_path.mkdir(parents=True, exist_ok=True)
    isolated_srt = _atomic_write_text(out_path / f"captions_short_{slug}.{language}.srt", srt_text)
    isolated_vtt = _atomic_write_text(out_path / f"captions_short_{slug}.{language}.vtt", vtt_text)

    if isolated is True:
        srt_path = isolated_srt
        vtt_path = isolated_vtt
    elif isolated is False or cls_name == DEFAULT_SHORT_SCENE:
        srt_path = _atomic_write_text(out_path / f"captions_short.{language}.srt", srt_text)
        vtt_path = _atomic_write_text(out_path / f"captions_short.{language}.vtt", vtt_text)
    else:
        srt_path = isolated_srt
        vtt_path = isolated_vtt

    problems: list[tuple[int, str]] = []
    vtt_check = validate_webvtt(vtt_text)
    if not vtt_check["ok"]:
        for err in vtt_check["errors"]:
            problems.append((0, f"webvtt: {err}"))

    # Validate both SRT and VTT against template/scripts/captions.py Netflix Arabic rules
    cap_script = REPO_ROOT / "template" / "scripts" / "captions.py"
    spec = importlib.util.spec_from_file_location("_template_captions_validator", cap_script)
    assert spec is not None and spec.loader is not None
    template_captions = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(template_captions)

    for label, path in (("srt", srt_path), ("vtt", vtt_path)):
        _, file_problems = template_captions.validate_file(
            path, max_cpl=max_cpl, max_cps=max_cps
        )
        for idx, msg in file_problems:
            problems.append((idx, f"{label}: {msg}"))

    return srt_path, vtt_path, len(cues), problems


def generate_all_short_captions(
    out_dir: str | Path = DELIVER_DIR,
    language: str = "ar",
    max_cpl: int = 28,
    max_cps: float = 20.0,
) -> dict[str, tuple[Path, Path, int, list[tuple[int, str]]]]:
    """Batch-export isolated captions for all 5 cataloged Shorts."""
    _ensure_repo_root_import_order()
    from shorts.scene import SHORTS_CATALOG

    results: dict[str, tuple[Path, Path, int, list[tuple[int, str]]]] = {}
    for slug in SHORTS_CATALOG:
        results[slug] = generate_short_captions(
            scene_name=slug,
            out_dir=out_dir,
            language=language,
            max_cpl=max_cpl,
            max_cps=max_cps,
        )
    return results


def _manim_quality_spec(mode: str) -> tuple[str, int]:
    if mode == "master":
        return "3840,2160", 60
    if mode == "draft":
        return "854,480", 15
    return "1280,720", 30


def _manim_quality_args(mode: str) -> list[str]:
    res, fps = _manim_quality_spec(mode)
    return ["-r", res, "--fps", str(fps)]


def _manim_quality_folder(resolution: str, fps: int) -> str:
    parts = [p.strip() for p in str(resolution).split(",")]
    height = int(parts[1]) if len(parts) == 2 else int(parts[0])
    return f"{height}p{int(fps)}"


def _resolve_rendered_output(
    media_root: Path,
    source_file: str | Path,
    scene_name: str,
    quality_folder: str,
    ext: str = "mp4",
) -> Path:
    """Locate a Manim rendered output deterministically by `<stem>/<quality_folder>/<scene>.<ext>`
    rather than mtime-scanning across unrelated builds."""
    stem = Path(source_file).stem
    expected = media_root / "videos" / stem / quality_folder / f"{scene_name}.{ext}"
    if expected.is_file():
        return expected
    stem_dir = media_root / "videos" / stem
    if stem_dir.is_dir():
        stem_matches = sorted(stem_dir.rglob(f"{scene_name}.{ext}"))
        if stem_matches:
            return stem_matches[0]
    fallback = sorted(media_root.rglob(f"{scene_name}.{ext}"))
    if fallback:
        return fallback[0]
    raise FileNotFoundError(
        f"Rendered output not found for {scene_name} (expected {expected})"
    )


def _manim_quality_dir(
    mode: str | None = None,
    *,
    resolution: str | None = None,
    fps: int | None = None,
) -> str:
    """Return the exact deterministic Manim output quality directory name (e.g. `2160p60`, `720p30`, `480p15`)."""
    if resolution is not None:
        parts = [p.strip() for p in str(resolution).split(",")]
        if len(parts) == 2 and parts[1].isdigit():
            h = int(parts[1])
            f = int(fps or 30)
            return f"{h}p{f}"
    if mode == "master":
        return "2160p60"
    if mode == "draft":
        return "480p15"
    return "720p30"


def _expected_manim_video_path(
    media_root: Path,
    source_file: str | Path,
    scene_name: str,
    quality_dir: str,
) -> Path:
    """Resolve the exact Manim output MP4 path deterministically without mtime scanning."""
    stem = Path(source_file).stem
    exact = media_root / "videos" / stem / quality_dir / f"{scene_name}.mp4"
    if exact.is_file():
        return exact
    # Deterministic fallback within the exact file stem directory (never cross-file mtime scan)
    stem_dir = media_root / "videos" / stem
    if stem_dir.is_dir():
        candidates = sorted(stem_dir.glob(f"*/{scene_name}.mp4"))
        if candidates:
            return candidates[-1]
    raise FileNotFoundError(
        f"Rendered video not found for {scene_name} at expected path {exact}"
    )


def _chapter_owned_shot_tokens(repo_root: Path) -> dict[int, set[str]]:
    """Map each chapter number to its owned shot class names, module stems, and chapter tags."""
    _, by_file = discover_shot_classes(repo_root=repo_root)
    classes_by_stem: dict[str, set[str]] = {}
    for rel_name, entries in by_file.items():
        stem = Path(rel_name).stem
        cls_names = {cls_name for cls_name, _, _ in entries}
        classes_by_stem.setdefault(stem, set()).update(cls_names)

    tokens_by_chapter: dict[int, set[str]] = {}
    for ch_num, anim_fname, cls_name, _title in CHAPTERS:
        tokens: set[str] = {
            cls_name,
            Path(anim_fname).stem,
            f"ch{ch_num:02d}",
        }
        for dep_fname in CHAPTER_SHOT_DEPS.get(ch_num, ()):
            dep_stem = Path(dep_fname).stem
            tokens.add(dep_stem)
            tokens.update(classes_by_stem.get(dep_stem, ()))
        tokens_by_chapter[ch_num] = tokens
    return tokens_by_chapter


def _project_media_manifest_for_chapter(
    manifest_path: Path,
    chapter_num: int,
    repo_root: Path,
) -> bytes:
    """Return a deterministic chapter-scoped JSON projection of `assets/media_manifest.json`.

    Falls back to raw file bytes if the manifest is unreadable, malformed, or not a list of
    dict records. Shared (`realmedia`), empty-`shots`, or unmapped records are conservatively
    included in every chapter to guarantee sound cache invalidation.
    """
    raw_bytes = manifest_path.read_bytes()
    try:
        data = json.loads(raw_bytes.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        return raw_bytes
    if not isinstance(data, list) or not all(isinstance(rec, dict) for rec in data):
        return raw_bytes

    tokens_by_chapter = _chapter_owned_shot_tokens(repo_root)
    owned = tokens_by_chapter.get(chapter_num, set())
    all_mapped: set[str] = set()
    for toks in tokens_by_chapter.values():
        all_mapped.update(toks)

    selected: list[dict[str, Any]] = []
    for rec in data:
        shots = rec.get("shots")
        if not isinstance(shots, list) or len(shots) == 0:
            selected.append(rec)
            continue
        include = False
        for tok in shots:
            if not isinstance(tok, str) or not tok.strip():
                include = True
                break
            if tok == "realmedia" or tok in owned or tok not in all_mapped:
                include = True
                break
        if include:
            selected.append(rec)

    return json.dumps(selected, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")


def _project_alignment_manifest_for_chapter(
    align_path: Path,
    chapter_num: int,
) -> bytes:
    """Return a deterministic chapter-scoped JSON projection of a multi-chapter alignment manifest.

    Projects only `chapters[chXX]` and `chapter_timings[chXX]` (matching `components/cues.py`).
    Falls back to raw file bytes for malformed JSON or flat legacy cue maps.
    """
    raw_bytes = align_path.read_bytes()
    try:
        data = json.loads(raw_bytes.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        return raw_bytes
    if not isinstance(data, dict) or not isinstance(data.get("chapters"), dict):
        return raw_bytes

    ch_id = f"ch{chapter_num:02d}"
    timings = data.get("chapter_timings")
    projected = {
        "chapter": data["chapters"].get(ch_id),
        "chapter_timing": timings.get(ch_id) if isinstance(timings, dict) else None,
    }
    return json.dumps(projected, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")


def compute_chapter_content_hash(
    chapter_num: int,
    mode: str = "preview",
    alignment_path: str | Path | None = None,
    repo_root: str | Path = REPO_ROOT,
) -> str:
    """Compute a deterministic SHA-256 content hash for a chapter build, including
    shared rendering modules (`theme.py`, `arabic_text.py`, `common.py`, `episode_facts.py`,
    `realmedia.py`, `components/*.py`) and chapter-scoped projections of
    `assets/media_manifest.json` and `build/alignment-manifest.json`."""
    match = [c for c in CHAPTERS if c[0] == chapter_num]
    if not match:
        raise ValueError(f"Unknown chapter number: {chapter_num}")
    _, anim_fname, cls_name, _title = match[0]
    root = Path(repo_root)

    h = hashlib.sha256()
    h.update(f"chapter={chapter_num}|cls={cls_name}|mode={mode}\n".encode("utf-8"))

    comp_dir = root / "components"
    component_files = (
        sorted(p for p in comp_dir.glob("*.py") if p.is_file())
        if comp_dir.is_dir()
        else [comp_dir / "sync.py"]
    )
    media_manifest_dep = root / "assets" / "media_manifest.json"
    default_align_dep = root / "build" / "alignment-manifest.json"
    explicit_align_dep = Path(alignment_path) if alignment_path is not None else None

    dep_files: list[Path] = [
        root / anim_fname,
        *[root / sname for sname in CHAPTER_SHOT_DEPS.get(chapter_num, ())],
        root / "videos" / "iraq-digital-govt" / "chapters" / "anim_base.py",
        root / "videos" / "iraq-digital-govt" / "episode_facts.py",
        root / "pipeline" / "theme.py",
        root / "pipeline" / "arabic_text.py",
        root / "pipeline" / "common.py",
        root / "pipeline" / "episode_facts.py",
        root / "pipeline" / "realmedia.py",
        *component_files,
        media_manifest_dep,
        default_align_dep,
        root / "build" / f"cues-ch{chapter_num:02d}-asr.json",
        root / "build" / f"cues-ch{chapter_num:02d}.json",
    ]
    if explicit_align_dep is not None:
        dep_files.append(explicit_align_dep)

    seen_deps: set[Path] = set()
    for dep in dep_files:
        if dep in seen_deps:
            continue
        seen_deps.add(dep)
        try:
            rel_label = str(dep.relative_to(root))
        except ValueError:
            rel_label = dep.name
        h.update(f"file={rel_label}\n".encode("utf-8"))
        if dep.is_file():
            if dep == media_manifest_dep:
                h.update(_project_media_manifest_for_chapter(dep, chapter_num, root))
            elif dep == default_align_dep or (explicit_align_dep is not None and dep == explicit_align_dep):
                h.update(_project_alignment_manifest_for_chapter(dep, chapter_num))
            else:
                h.update(dep.read_bytes())
        else:
            h.update(b"<missing>\n")
    return h.hexdigest()


def load_build_state(state_path: str | Path = DEFAULT_STATE_PATH) -> dict[str, Any]:
    p = Path(state_path)
    if not p.is_file():
        return {"chapters": {}}
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
        if isinstance(data, dict) and isinstance(data.get("chapters"), dict):
            return data
    except (json.JSONDecodeError, OSError):
        pass
    return {"chapters": {}}


def save_build_state(state: dict[str, Any], state_path: str | Path = DEFAULT_STATE_PATH) -> Path:
    return _atomic_write_text(state_path, json.dumps(state, ensure_ascii=False, indent=2))


def is_chapter_output_valid(output_path: str | Path | None) -> bool:
    if not output_path:
        return False
    p = Path(output_path)
    return p.is_file() and p.stat().st_size > 0


def _state_key(chapter_num: int, mode: str) -> str:
    return f"ch{chapter_num:02d}:{mode}"


def render_chapter(
    chapter_num: int,
    mode: str = "preview",
    *,
    resume: bool = False,
    alignment_path: str | Path | None = None,
    state_path: str | Path | None = None,
    output_dir: str | Path | None = None,
    timeout: float = DEFAULT_CHAPTER_RENDER_TIMEOUT,
    repo_root: str | Path = REPO_ROOT,
    precomputed_hash: str | None = None,
) -> Path:
    """Render a single animated chapter via Manim with explicit timeout, deterministic
    audio-alignment handoff, atomic output promotion, and optional `--resume` skipping."""
    match = [c for c in CHAPTERS if c[0] == chapter_num]
    if not match:
        raise ValueError(f"Unknown chapter number: {chapter_num}")
    _, fname, cls_name, _title = match[0]
    root = Path(repo_root)
    st_path = Path(state_path) if state_path is not None else (root / "build" / "chapter_build_state.json")
    s_key = _state_key(chapter_num, mode)

    content_hash = (
        precomputed_hash
        if precomputed_hash is not None
        else compute_chapter_content_hash(
            chapter_num, mode=mode, alignment_path=alignment_path, repo_root=root,
        )
    )

    if resume:
        state = load_build_state(st_path)
        rec = state["chapters"].get(s_key)
        if (
            isinstance(rec, dict)
            and rec.get("status") == "ok"
            and rec.get("hash") == content_hash
            and is_chapter_output_valid(rec.get("output"))
        ):
            print(f"[build_video] resume: skipping up-to-date {cls_name} ({mode}) -> {rec['output']}")
            return Path(rec["output"])

    env = dict(os.environ)
    if alignment_path is not None:
        ap = Path(alignment_path)
        if not ap.is_file():
            raise FileNotFoundError(f"Alignment manifest not found: {ap}")
        env[ALIGNMENT_ENV_VAR] = str(ap.resolve())
    else:
        default_manifest = root / "build" / "alignment-manifest.json"
        if default_manifest.is_file():
            env[ALIGNMENT_ENV_VAR] = str(default_manifest.resolve())

    res_str, fps_val = _manim_quality_spec(mode)
    q_folder = _manim_quality_folder(res_str, fps_val)
    cmd = [
        sys.executable, "-m", "manim", "render",
        *_manim_quality_args(mode),
        str(root / fname), cls_name,
    ]
    print(f"[build_video] running: {' '.join(cmd)}")
    try:
        subprocess.run(cmd, cwd=str(root), env=env, check=True, timeout=timeout)
        media_root = root / "media"
        rendered = _expected_manim_video_path(
            media_root, fname, cls_name, _manim_quality_dir(mode)
        )
        if output_dir is not None:
            dest = Path(output_dir) / f"{cls_name}.mp4"
            final_path = _atomic_copy_file(rendered, dest)
        else:
            final_path = rendered
    except Exception as exc:
        if resume or state_path is not None:
            state = load_build_state(st_path)
            state["chapters"][s_key] = {
                "chapter": chapter_num,
                "mode": mode,
                "hash": content_hash,
                "status": "failed",
                "error": str(exc),
            }
            save_build_state(state, st_path)
        raise

    if resume or state_path is not None:
        state = load_build_state(st_path)
        state["chapters"][s_key] = {
            "chapter": chapter_num,
            "mode": mode,
            "hash": content_hash,
            "status": "ok",
            "output": str(final_path),
        }
        save_build_state(state, st_path)
    return final_path


def _render_chapter_worker(task: tuple) -> tuple[int, str, str]:
    """Top-level picklable worker for `ProcessPoolExecutor` parallel chapter builds."""
    chapter_num, mode, alignment_path, output_dir, timeout, repo_root, content_hash = task
    out_path = render_chapter(
        chapter_num,
        mode=mode,
        resume=False,
        alignment_path=alignment_path,
        state_path=None,
        output_dir=output_dir,
        timeout=timeout,
        repo_root=repo_root,
        precomputed_hash=content_hash,
    )
    return chapter_num, str(out_path), content_hash


def render_chapters_parallel(
    chapter_nums: list[int] | tuple[int, ...] | None = None,
    mode: str = "preview",
    *,
    workers: int = 1,
    resume: bool = False,
    alignment_path: str | Path | None = None,
    state_path: str | Path | None = None,
    output_dir: str | Path | None = None,
    timeout: float = DEFAULT_CHAPTER_RENDER_TIMEOUT,
    repo_root: str | Path = REPO_ROOT,
    render_fn: Callable[..., Path] | None = None,
) -> list[Path]:
    """Render chapters with bounded parallelism (`ProcessPoolExecutor`), deterministic
    ordering, atomic `--resume` state tracking, and clean error aggregation."""
    nums = list(chapter_nums) if chapter_nums is not None else [c[0] for c in CHAPTERS]
    if workers < 1:
        raise ValueError(f"workers must be >= 1, got {workers}")
    root = Path(repo_root)
    st_path = Path(state_path) if state_path is not None else (root / "build" / "chapter_build_state.json")
    out_dir = Path(output_dir) if output_dir is not None else (root / "build" / "chapters" / mode)

    state = load_build_state(st_path)
    results: dict[int, Path] = {}
    hashes: dict[int, str] = {}
    to_build: list[int] = []

    for num in nums:
        ch_hash = compute_chapter_content_hash(
            num, mode=mode, alignment_path=alignment_path, repo_root=root,
        )
        hashes[num] = ch_hash
        s_key = _state_key(num, mode)
        rec = state["chapters"].get(s_key)
        if (
            resume
            and isinstance(rec, dict)
            and rec.get("status") == "ok"
            and rec.get("hash") == ch_hash
            and is_chapter_output_valid(rec.get("output"))
        ):
            print(f"[build_video] resume: skipping up-to-date Chapter{num:02d} ({mode})")
            results[num] = Path(rec["output"])
        else:
            to_build.append(num)

    failures: dict[int, str] = {}
    if to_build:
        if workers == 1:
            for num in to_build:
                try:
                    if render_fn is not None:
                        vp = Path(render_fn(num, mode=mode))
                    else:
                        vp = render_chapter(
                            num,
                            mode=mode,
                            resume=False,
                            alignment_path=alignment_path,
                            state_path=None,
                            output_dir=out_dir,
                            timeout=timeout,
                            repo_root=root,
                            precomputed_hash=hashes[num],
                        )
                    results[num] = vp
                    state["chapters"][_state_key(num, mode)] = {
                        "chapter": num,
                        "mode": mode,
                        "hash": hashes[num],
                        "status": "ok",
                        "output": str(vp),
                    }
                    save_build_state(state, st_path)
                except Exception as exc:
                    failures[num] = str(exc)
                    state["chapters"][_state_key(num, mode)] = {
                        "chapter": num,
                        "mode": mode,
                        "hash": hashes[num],
                        "status": "failed",
                        "error": str(exc),
                    }
                    save_build_state(state, st_path)
        else:
            pool_workers = min(int(workers), len(to_build))
            if render_fn is None:
                with concurrent.futures.ProcessPoolExecutor(max_workers=pool_workers) as pool:
                    fut_map = {
                        pool.submit(
                            _render_chapter_worker,
                            (num, mode, alignment_path, out_dir, timeout, root, hashes[num]),
                        ): num
                        for num in to_build
                    }
                    for fut in concurrent.futures.as_completed(fut_map):
                        num = fut_map[fut]
                        try:
                            _n, out_str, ch_hash = fut.result()
                            results[num] = Path(out_str)
                            state["chapters"][_state_key(num, mode)] = {
                                "chapter": num,
                                "mode": mode,
                                "hash": ch_hash,
                                "status": "ok",
                                "output": out_str,
                            }
                        except Exception as exc:
                            failures[num] = str(exc)
                            state["chapters"][_state_key(num, mode)] = {
                                "chapter": num,
                                "mode": mode,
                                "hash": hashes[num],
                                "status": "failed",
                                "error": str(exc),
                            }
                        save_build_state(state, st_path)
            else:
                with concurrent.futures.ThreadPoolExecutor(max_workers=pool_workers) as pool:
                    fut_map = {pool.submit(render_fn, num, mode=mode): num for num in to_build}
                    for fut in concurrent.futures.as_completed(fut_map):
                        num = fut_map[fut]
                        try:
                            vp = Path(fut.result())
                            results[num] = vp
                            state["chapters"][_state_key(num, mode)] = {
                                "chapter": num,
                                "mode": mode,
                                "hash": hashes[num],
                                "status": "ok",
                                "output": str(vp),
                            }
                        except Exception as exc:
                            failures[num] = str(exc)
                            state["chapters"][_state_key(num, mode)] = {
                                "chapter": num,
                                "mode": mode,
                                "hash": hashes[num],
                                "status": "failed",
                                "error": str(exc),
                            }
                        save_build_state(state, st_path)

    if failures:
        raise ChapterBuildError(failures)

    return [results[num] for num in nums]


def concat_chapters_crossfade(
    video_paths,
    out_path,
    xfade_dur=0.45,
    mezzanine_codec: str = "ffv1",
    delivery: bool | None = None,
    *,
    mezzanine: bool | None = None,
    timeout=DEFAULT_FFMPEG_TIMEOUT,
    probe_timeout=DEFAULT_FFPROBE_TIMEOUT,
):
    """Concatenate chapter MP4s with direct image-to-image crossfades via
    `audio_master.concat_chapters_mezzanine()` (lossless mezzanine by default or when
    `mezzanine=True`/`delivery=False`, or single-pass BT.709 `+faststart` delivery)."""
    if mezzanine is not None:
        delivery_flag = not mezzanine
    elif delivery is not None:
        delivery_flag = bool(delivery)
    else:
        delivery_flag = False
    return audio_master.concat_chapters_mezzanine(
        video_paths,
        out_path,
        xfade_dur=xfade_dur,
        mezzanine_codec=mezzanine_codec,
        delivery=delivery_flag,
        timeout=timeout,
        probe_timeout=probe_timeout,
    )


def build_master_sfx_timeline(
    chapter_videos: Sequence[str | Path] | None = None,
    *,
    chapter_nums: Sequence[int] | None = None,
    build_dir: str | Path = BUILD_DIR,
    out_path: str | Path | None = None,
    xfade_dur: float = 0.45,
    add_chapter_transitions: bool = True,
    probe_timeout: float = DEFAULT_FFPROBE_TIMEOUT,
) -> tuple[dict[str, Any], Path]:
    """Merge real per-chapter `sfx-chXX.timeline.json` files using exact crossfade offsets
    via `audio_master.merge_chapter_sfx_timelines()` (never fake 60s intervals)."""
    bdir = Path(build_dir)
    dest = Path(out_path) if out_path is not None else (bdir / "sfx.timeline.json")

    vid_by_chapter: dict[int, Path] = {}
    if chapter_videos:
        for idx, vp in enumerate(chapter_videos, start=1):
            p = Path(vp)
            if chapter_nums is not None and idx - 1 < len(chapter_nums):
                ch_n = int(chapter_nums[idx - 1])
            else:
                m = re.search(r"Chapter(\d{2})", p.stem)
                ch_n = int(m.group(1)) if m else idx
            vid_by_chapter[ch_n] = p

    probe_targets: list[tuple[int, Path]] = []
    for ch_num, _fname, _cls_name, _title in CHAPTERS:
        vp = vid_by_chapter.get(ch_num)
        if vp is not None and vp.is_file():
            probe_targets.append((ch_num, vp))

    probed_durations: dict[int, float] = {}
    if len(probe_targets) > 1:
        max_w = min(8, len(probe_targets))
        with concurrent.futures.ThreadPoolExecutor(max_workers=max_w) as pool:
            durs = list(
                pool.map(
                    lambda item: audio_master.probe_media_duration(item[1], timeout=probe_timeout),
                    probe_targets,
                )
            )
        for (ch_num, _vp), dur_val in zip(probe_targets, durs):
            probed_durations[ch_num] = dur_val
    elif len(probe_targets) == 1:
        ch_num, vp = probe_targets[0]
        probed_durations[ch_num] = audio_master.probe_media_duration(vp, timeout=probe_timeout)

    chapter_specs: list[dict[str, Any]] = []
    for ch_num, _fname, _cls_name, _title in CHAPTERS:
        ch_id = f"ch{ch_num:02d}"
        tl_candidate = bdir / f"sfx-{ch_id}.timeline.json"
        if ch_num in probed_durations:
            dur = probed_durations[ch_num]
        elif tl_candidate.is_file():
            try:
                tl_data = json.loads(tl_candidate.read_text(encoding="utf-8"))
                max_t = max((float(s.get("t", 0.0)) for s in tl_data.get("sounds", [])), default=0.0)
                dur = max(10.0, max_t + 2.0)
            except (json.JSONDecodeError, OSError, ValueError):
                dur = 45.0
        else:
            continue
        spec: dict[str, Any] = {"chapter_id": ch_id, "duration": dur}
        if tl_candidate.is_file():
            spec["timeline_path"] = tl_candidate
        chapter_specs.append(spec)

    if not chapter_specs:
        ledger_p = bdir / "ledger.json"
        total_dur = 0.0
        if ledger_p.is_file():
            try:
                total_dur = float(json.loads(ledger_p.read_text(encoding="utf-8")).get("audio_duration") or 0.0)
            except (json.JSONDecodeError, OSError, ValueError):
                total_dur = 0.0
        per_ch = max(10.0, total_dur / len(CHAPTERS)) if total_dur > 0 else 45.0
        for ch_num, _fname, _cls_name, _title in CHAPTERS:
            ch_id = f"ch{ch_num:02d}"
            spec = {"chapter_id": ch_id, "duration": round(per_ch, 3)}
            tl_candidate = bdir / f"sfx-{ch_id}.timeline.json"
            if tl_candidate.is_file():
                spec["timeline_path"] = tl_candidate
            chapter_specs.append(spec)

    return audio_master.merge_chapter_sfx_timelines(
        chapter_specs,
        xfade_dur=xfade_dur,
        out_path=dest,
        add_chapter_transitions=add_chapter_transitions,
        ensure_assets=True,
    )


# ---------------------------------------------------------------------------
# Modified-Shot Discovery & Visual Verification (--modified-only)
# ---------------------------------------------------------------------------

def discover_shot_classes(repo_root=REPO_ROOT):
    """Parse all shots*.py files via AST and index Scene subclasses by name and file.

    Returns:
        (by_name, by_file) where:
          by_name: dict[str, tuple[str, int, int]] -> {cls_name: (fname, start_line, end_line)}
          by_file: dict[str, list[tuple[str, int, int]]] -> {fname: [(cls_name, start_line, end_line), ...]}
    """
    root = Path(repo_root)
    by_name = {}
    by_file = {}
    ep_chapters = root / "videos" / "iraq-digital-govt" / "chapters"
    shot_candidates = (
        sorted(list(ep_chapters.glob("shots*.py")) if ep_chapters.is_dir() else [])
        + sorted(list((root / "chapters").glob("shots*.py")) if (root / "chapters").is_dir() else [])
        + sorted(root.glob("shots*.py"))
    )
    for p in shot_candidates:
        rel_name = p.relative_to(root).as_posix()
        tree = ast.parse(p.read_text(encoding="utf-8"), filename=str(p))
        classes = []
        for node in tree.body:
            if not isinstance(node, ast.ClassDef):
                continue
            bases = [ast.unparse(b) for b in node.bases]
            if bases and not any("Scene" in b for b in bases):
                continue
            start_line = min([node.lineno] + [d.lineno for d in node.decorator_list])
            end_line = node.end_lineno or node.lineno
            classes.append((node.name, start_line, end_line))
            by_name[node.name] = (rel_name, start_line, end_line)
        by_file[rel_name] = classes
    return by_name, by_file


def parse_shot_list(shots):
    """Normalize a string or iterable of shot names (comma/whitespace-separated) into a unique list."""
    if not shots:
        return []
    items = [shots] if isinstance(shots, str) else list(shots)
    out = []
    seen = set()
    for item in items:
        for tok in re.split(r"[\s,]+", str(item).strip()):
            if tok and tok not in seen:
                seen.add(tok)
                out.append(tok)
    return out


_DIFF_HEADER_RE = re.compile(r"^\+\+\+\s+b/(.+)$")
_HUNK_HEADER_RE = re.compile(r"^@@\s+-\d+(?:,\d+)?\s+\+(\d+)(?:,(\d+))?\s+@@")


def parse_git_diff_modified_shots(diff_text, by_file):
    """Map unified-0 git diff hunks to the exact modified (filename, shot_class) pairs."""
    matched_set = set()
    module_wide_files = set()
    cur_file = None

    for line in diff_text.splitlines():
        if line.startswith("+++ "):
            m = _DIFF_HEADER_RE.match(line)
            fname = m.group(1).strip() if m else None
            cur_file = fname if fname in by_file else None
            continue
        if cur_file is None:
            continue
        hm = _HUNK_HEADER_RE.match(line)
        if not hm:
            continue
        new_start = int(hm.group(1))
        new_count = int(hm.group(2)) if hm.group(2) is not None else 1
        changed_lines = [max(1, new_start)] if new_count == 0 else range(new_start, new_start + new_count)
        classes = by_file[cur_file]
        for lineno in changed_lines:
            hit_class = False
            for cls_name, start_line, end_line in classes:
                if start_line <= lineno <= end_line:
                    matched_set.add((cur_file, cls_name))
                    hit_class = True
            if not hit_class:
                module_wide_files.add(cur_file)

    for fname in module_wide_files:
        for cls_name, _, _ in by_file.get(fname, []):
            matched_set.add((fname, cls_name))

    ordered = []
    for fname, classes in by_file.items():
        for cls_name, _, _ in classes:
            if (fname, cls_name) in matched_set:
                ordered.append((fname, cls_name))
    return ordered


def _git_run(args, repo_root=REPO_ROOT, timeout=DEFAULT_GIT_TIMEOUT):
    res = subprocess.run(
        ["git", *args],
        cwd=str(repo_root),
        capture_output=True,
        text=True,
        timeout=timeout,
    )
    return res.returncode, res.stdout


def detect_modified_shots(base_ref=None, repo_root=REPO_ROOT):
    """Detect shots*.py Scene subclasses modified in git diff (working tree or branch).

    When base_ref is omitted:
      1. Inspects working-tree/staged changes against HEAD + untracked shots*.py files.
      2. If working tree has no shots*.py edits, inspects commits on HEAD since merge-base
         with origin/main (or main).
    """
    _, by_file = discover_shot_classes(repo_root=repo_root)
    matched = []
    seen = set()

    def _add(pairs):
        for pair in pairs:
            if pair not in seen:
                seen.add(pair)
                matched.append(pair)

    _shot_globs = ("videos/iraq-digital-govt/chapters/shots*.py", "chapters/shots*.py", "shots*.py")
    # Untracked shots*.py files count as modified
    rc_untracked, out_untracked = _git_run(
        ["ls-files", "--others", "--exclude-standard", "--", *_shot_globs],
        repo_root=repo_root,
    )
    if rc_untracked == 0:
        for rel in out_untracked.splitlines():
            fname = rel.strip()
            if fname in by_file:
                _add([(fname, cls_name) for cls_name, _, _ in by_file[fname]])

    if base_ref:
        rc, diff_out = _git_run(
            ["diff", "-M", "--unified=0", base_ref, "--", *_shot_globs],
            repo_root=repo_root,
        )
        if rc == 0 and diff_out:
            _add(parse_git_diff_modified_shots(diff_out, by_file))
        return matched

    # 1. Working tree & staged changes vs HEAD
    rc, diff_wt = _git_run(["diff", "-M", "--unified=0", "HEAD", "--", *_shot_globs], repo_root=repo_root)
    if rc == 0 and diff_wt:
        _add(parse_git_diff_modified_shots(diff_wt, by_file))
    if matched:
        return matched

    # 2. Clean working tree -> compare committed branch changes against base branch merge-base
    rc_head, head_sha = _git_run(["rev-parse", "HEAD"], repo_root=repo_root)
    head_sha = head_sha.strip()
    if rc_head != 0 or not head_sha:
        return matched

    for candidate in ("origin/main", "main"):
        rc_mb, mb_out = _git_run(["merge-base", "HEAD", candidate], repo_root=repo_root)
        mb_sha = mb_out.strip()
        if rc_mb == 0 and mb_sha:
            if mb_sha != head_sha:
                rc_br, diff_br = _git_run(
                    ["diff", "-M", "--unified=0", f"{mb_sha}..HEAD", "--", *_shot_globs],
                    repo_root=repo_root,
                )
                if rc_br == 0 and diff_br:
                    _add(parse_git_diff_modified_shots(diff_br, by_file))
            break
    return matched


def resolve_smoke_targets(shots=None, modified_only=True, base_ref=None, repo_root=REPO_ROOT):
    """Resolve smoke-render targets respecting explicit --shots or --modified-only git-diff filtering."""
    shot_names = parse_shot_list(shots)
    if shot_names:
        by_name, _ = discover_shot_classes(repo_root=repo_root)
        unknown = [s for s in shot_names if s not in by_name]
        if unknown:
            raise ValueError(f"Unknown shot class(es): {', '.join(unknown)}")
        return [(by_name[s][0], s, f"smoke_{s}.png") for s in shot_names]

    if modified_only:
        mod_shots = detect_modified_shots(base_ref=base_ref, repo_root=repo_root)
        if len(mod_shots) > 12:
            # Repo-wide refactor touching many shots: render canonical representative smoke targets
            return list(DEFAULT_SMOKE_TARGETS)
        return [(fname, cls_name, f"smoke_{cls_name}.png") for fname, cls_name in mod_shots]

    return list(DEFAULT_SMOKE_TARGETS)


def render_shot(
    shot_name: str,
    mode: str = "preview",
    *,
    section: str | None = None,
    timeout: float = DEFAULT_SHOT_RENDER_TIMEOUT,
    repo_root: str | Path = REPO_ROOT,
    media_dir: str | Path | None = None,
) -> Path:
    """Render a single shot Scene via Manim without rendering untouched shots.

    When `media_dir` is provided, Manim writes intermediate cache files to `media_dir`
    and the finished MP4 is atomically promoted to the canonical `media/videos/<stem>/<quality>/<shot>.mp4` path.
    """
    root = Path(repo_root)
    by_name, _ = discover_shot_classes(repo_root=root)
    if shot_name not in by_name:
        raise ValueError(f"Unknown shot class: {shot_name}")
    fname, _, _ = by_name[shot_name]
    cmd = [
        sys.executable, "-m", "manim", "render",
        *_manim_quality_args(mode),
    ]
    if section:
        cmd.append("--save_sections")
    if media_dir is not None:
        cmd.extend(["--media_dir", str(media_dir)])
    cmd.extend([str(root / fname), shot_name])
    print(f"[build_video] running: {' '.join(cmd)}")
    subprocess.run(cmd, cwd=str(root), check=True, timeout=timeout)
    quality_dir = _manim_quality_dir(mode)
    effective_media = Path(media_dir) if media_dir is not None else (root / "media")
    rendered = _expected_manim_video_path(
        effective_media, fname, shot_name, quality_dir
    )
    if media_dir is not None:
        canonical = root / "media" / "videos" / Path(fname).stem / quality_dir / f"{shot_name}.mp4"
        if rendered.resolve() != canonical.resolve():
            return _atomic_copy_file(rendered, canonical)
    return rendered


def render_shots_parallel(
    shot_names: Sequence[str],
    mode: str = "preview",
    *,
    section: str | None = None,
    workers: int = 1,
    timeout: float = DEFAULT_SHOT_RENDER_TIMEOUT,
    repo_root: str | Path = REPO_ROOT,
) -> list[Path]:
    """Render multiple shot Scenes sequentially (`workers == 1`) or concurrently (`workers > 1`)
    in isolated per-shot temporary media directories, returning canonical MP4 paths in input order."""
    if workers < 1:
        raise ValueError(f"workers must be >= 1, got {workers}")
    names = list(shot_names)
    if not names:
        return []
    sig_params = inspect.signature(render_shot).parameters

    def _render_one(shot_name: str) -> Path:
        call_kwargs: dict[str, Any] = {"mode": mode}
        if section is not None and "section" in sig_params:
            call_kwargs["section"] = section
        if "timeout" in sig_params:
            call_kwargs["timeout"] = timeout
        if "repo_root" in sig_params:
            call_kwargs["repo_root"] = repo_root
        if workers > 1 and "media_dir" in sig_params:
            with tempfile.TemporaryDirectory(prefix=f"manim_shot_{shot_name}_") as tmp_dir:
                call_kwargs["media_dir"] = Path(tmp_dir)
                return render_shot(shot_name, **call_kwargs)
        return render_shot(shot_name, **call_kwargs)

    return _run_batch_parallel(names, _render_one, workers=workers, key_fn=str)


def resolve_section_targets(
    section: str,
    repo_root: str | Path = REPO_ROOT,
) -> list[str]:
    """Resolve a `--section` selector (exact shot name, substring, or chapter tag like `ch01`)
    into matching shot class names."""
    token = str(section or "").strip()
    if not token:
        return []
    by_name, by_file = discover_shot_classes(repo_root=repo_root)
    if token in by_name:
        return [token]
    low = token.lower()
    m_ch = re.match(r"^(?:ch|chapter)?0?(\d{1,2})$", low)
    if m_ch:
        ch_num = int(m_ch.group(1))
        deps = CHAPTER_SHOT_DEPS.get(ch_num, ())
        matched = [cls_name for fname in deps for cls_name, _, _ in by_file.get(fname, ())]
        if matched:
            return matched
    return [name for name in by_name if low in name.lower()]


def _snapshot_watch_files(paths: Iterable[str | Path]) -> dict[Path, tuple[int, int]]:
    snap: dict[Path, tuple[int, int]] = {}
    for raw in paths:
        p = Path(raw)
        if p.is_file():
            st = p.stat()
            snap[p] = (st.st_mtime_ns, st.st_size)
        elif p.is_dir():
            for child in sorted(p.rglob("*.py")):
                if child.is_file():
                    st = child.stat()
                    snap[child] = (st.st_mtime_ns, st.st_size)
    return snap


DEFAULT_ERROR_STATE_PATH = BUILD_DIR / "last_error.json"


def save_error_state(
    exc: BaseException | str,
    *,
    stage: str = "build",
    changed_files: Sequence[str | Path] | None = None,
    state_path: str | Path = DEFAULT_ERROR_STATE_PATH,
) -> Path:
    """Persist structured error diagnostics to JSON so watch mode and CLI runs never lose failure state."""
    payload = {
        "timestamp_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "stage": str(stage),
        "error_type": type(exc).__name__ if isinstance(exc, BaseException) else "Error",
        "message": str(exc),
        "changed_files": [str(p) for p in (changed_files or ())],
    }
    return _atomic_write_text(state_path, json.dumps(payload, ensure_ascii=False, indent=2))


def load_error_state(state_path: str | Path = DEFAULT_ERROR_STATE_PATH) -> dict[str, Any] | None:
    """Load persisted error state JSON if present, else None."""
    p = Path(state_path)
    if not p.is_file():
        return None
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else None
    except (OSError, json.JSONDecodeError):
        return None


def watch_and_rerender(
    watch_paths: Sequence[str | Path],
    render_callback: Callable[[list[Path]], Any],
    *,
    poll_interval: float = 0.5,
    max_cycles: int | None = None,
    stop_event: threading.Event | None = None,
    error_state_path: str | Path | None = None,
) -> list[list[Path]]:
    """Poll `watch_paths` for file saves and invoke `render_callback(changed_files)` on change.

    Hardened to catch render/syntax exceptions without crashing the watch loop, persisting
    structured error diagnostics to `error_state_path` (`build/last_error.json` by default).
    """
    interval = max(0.01, float(poll_interval))
    err_path = Path(error_state_path) if error_state_path is not None else DEFAULT_ERROR_STATE_PATH
    prev = _snapshot_watch_files(watch_paths)
    triggered: list[list[Path]] = []
    cycles = 0
    try:
        while True:
            if stop_event is not None and stop_event.is_set():
                break
            if max_cycles is not None and cycles >= max_cycles:
                break
            time.sleep(interval)
            cycles += 1
            curr = _snapshot_watch_files(watch_paths)
            changed = sorted(
                p for p, sig in curr.items() if prev.get(p) != sig
            )
            prev = curr
            if changed:
                triggered.append(changed)
                try:
                    render_callback(changed)
                except Exception as exc:
                    save_error_state(exc, stage="watch_rerender", changed_files=changed, state_path=err_path)
                    print(
                        f"[build_video] watch render failed ({type(exc).__name__}: {exc}); "
                        f"error saved to {err_path} — waiting for next edit..."
                    )
    except KeyboardInterrupt:
        print("[build_video] watch mode stopped.")
    return triggered


def _parse_frame_spec(frame_spec: str | int | float) -> tuple[str, int | float]:
    """Parse `--frame <N|time>` into `('index', int)` or `('time', float_seconds)`."""
    if isinstance(frame_spec, int) and not isinstance(frame_spec, bool):
        if frame_spec < 0:
            raise ValueError(f"Frame index must be >= 0, got {frame_spec}")
        return "index", frame_spec
    raw = str(frame_spec).strip()
    if not raw:
        raise ValueError("Frame spec must not be empty")
    if re.fullmatch(r"\d+", raw):
        return "index", int(raw)
    if raw.endswith("s") and re.fullmatch(r"\d+(?:\.\d+)?s", raw):
        return "time", float(raw[:-1])
    if ":" in raw:
        parts = raw.split(":")
        if len(parts) == 2:
            return "time", int(parts[0]) * 60.0 + float(parts[1])
        if len(parts) == 3:
            return "time", int(parts[0]) * 3600.0 + int(parts[1]) * 60.0 + float(parts[2])
        raise ValueError(f"Invalid timestamp frame spec: {frame_spec!r}")
    val = float(raw)
    if val < 0:
        raise ValueError(f"Frame timestamp must be >= 0, got {frame_spec!r}")
    return "time", val


def _apply_layout_overlay(image_path: Path, out_path: Path) -> Path:
    """Draw SMPTE 80% safe-area guides (16:9) or 9:16 platform UI exclusion overlays onto PNG."""
    from PIL import Image, ImageDraw

    with Image.open(image_path).convert("RGBA") as base:
        w, h = base.size
        overlay = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        draw = ImageDraw.Draw(overlay)

        if h > w:
            # Native 9:16 Shorts platform UI safe-zone guides
            bottom_y = int(round(h * 0.65))
            right_x = int(round(w * 0.82))
            left_x = int(round(w * 0.05))
            top_y = int(round(h * 0.075))
            draw.rectangle([(0, bottom_y), (w, h)], fill=(239, 68, 68, 72))
            draw.rectangle([(right_x, 0), (w, bottom_y)], fill=(245, 184, 46, 64))
            draw.rectangle([(left_x, top_y), (right_x, bottom_y)], outline=(16, 185, 129, 230), width=max(2, w // 360))
        else:
            # 16:9 SMPTE 80% safe-area & center crosshair guides
            mx = int(round(w * 0.10))
            my = int(round(h * 0.10))
            draw.rectangle([(mx, my), (w - mx, h - my)], outline=(16, 185, 129, 230), width=max(2, w // 480))
            draw.line([(w // 2, 0), (w // 2, h)], fill=(56, 189, 248, 120), width=1)
            draw.line([(0, h // 2), (w, h // 2)], fill=(56, 189, 248, 120), width=1)

        composited = Image.alpha_composite(base, overlay).convert("RGB")
        out_path.parent.mkdir(parents=True, exist_ok=True)
        composited.save(out_path)
    return out_path


def _compute_visual_diff(current_path: Path, baseline_path: Path, diff_out_path: Path) -> dict[str, Any]:
    """Compute vectorized pixel-level visual diff metrics and write a highlighted diff PNG."""
    import numpy as np
    from PIL import Image

    with Image.open(current_path).convert("RGB") as cur_img, Image.open(baseline_path).convert("RGB") as base_img:
        if cur_img.size != base_img.size:
            base_img = base_img.resize(cur_img.size)
        w, h = cur_img.size
        cur_arr = np.asarray(cur_img, dtype=np.int16)
        base_arr = np.asarray(base_img, dtype=np.int16)
        diff_arr = np.abs(cur_arr - base_arr)

        mae = float(diff_arr.mean())
        rmse = float(np.sqrt(np.mean(diff_arr.astype(np.float64) ** 2)))
        max_diff = int(diff_arr.max()) if diff_arr.size else 0
        per_pixel_max = diff_arr.max(axis=2) if diff_arr.ndim == 3 else diff_arr
        changed_ratio = float(np.mean(per_pixel_max > 4)) if per_pixel_max.size else 0.0

        # Amplify diff by 4x for clear visual inspection
        amplified_arr = np.clip(diff_arr * 4, 0, 255).astype(np.uint8)
        diff_out_path.parent.mkdir(parents=True, exist_ok=True)
        Image.fromarray(amplified_arr, mode="RGB").save(diff_out_path)

    return {
        "baseline": str(baseline_path),
        "diff_image": str(diff_out_path),
        "width": w,
        "height": h,
        "mae": round(mae, 4),
        "rmse": round(rmse, 4),
        "max_diff": max_diff,
        "changed_pixel_ratio": round(changed_ratio, 6),
    }


def check_visual_diff_threshold(
    diff_report: dict[str, Any],
    *,
    threshold: float,
    metric: str = "mae",
) -> tuple[bool, float]:
    """Return `(passed, actual_value)` comparing visual diff metric against `threshold`."""
    actual = float(diff_report.get(metric, 0.0))
    return actual <= float(threshold), actual


def inspect_frame(
    source_path: str | Path,
    frame_spec: str | int | float = 0,
    out_path: str | Path | None = None,
    *,
    layout_overlay: bool = False,
    visual_diff_baseline: str | Path | None = None,
    timeout: float = DEFAULT_FFMPEG_TIMEOUT,
) -> dict[str, Any]:
    """Extract an exact frame (by index N or timestamp) from a rendered video (or inspect a PNG),
    optionally draw SMPTE/9:16 safe-zone overlays, and optionally compute a pixel-level visual diff."""
    from PIL import Image

    src = Path(source_path)
    if not src.is_file():
        raise FileNotFoundError(f"Frame inspection source not found: {src}")

    kind, value = _parse_frame_spec(frame_spec)
    dest = Path(out_path) if out_path is not None else (BUILD_DIR / f"inspect_{src.stem}.png")
    dest.parent.mkdir(parents=True, exist_ok=True)

    if src.suffix.lower() in {".png", ".jpg", ".jpeg", ".webp"}:
        _atomic_copy_file(src, dest)
    else:
        if kind == "index":
            cmd = [
                "ffmpeg", "-hide_banner", "-v", "error", "-y",
                "-i", str(src),
                "-vf", f"select=eq(n\\,{int(value)})",
                "-vsync", "vfr",
                "-frames:v", "1",
                str(dest),
            ]
        else:
            cmd = [
                "ffmpeg", "-hide_banner", "-v", "error", "-y",
                "-ss", f"{float(value):.3f}",
                "-i", str(src),
                "-frames:v", "1",
                str(dest),
            ]
        subprocess.run(cmd, check=True, timeout=timeout)
        if not dest.is_file() or dest.stat().st_size == 0:
            raise RuntimeError(f"Failed to extract frame {frame_spec!r} from {src}")

    with Image.open(dest) as im:
        width, height = im.size

    report: dict[str, Any] = {
        "source": str(src),
        "frame_spec": frame_spec,
        "frame_path": str(dest),
        "width": width,
        "height": height,
        "overlay_path": None,
        "visual_diff": None,
    }

    if visual_diff_baseline is not None:
        base_p = Path(visual_diff_baseline)
        if not base_p.is_file():
            raise FileNotFoundError(f"Visual diff baseline not found: {base_p}")
        diff_out = dest.with_name(f"{dest.stem}_diff.png")
        report["visual_diff"] = _compute_visual_diff(dest, base_p, diff_out)

    if layout_overlay:
        overlay_out = dest.with_name(f"{dest.stem}_overlay.png")
        _apply_layout_overlay(dest, overlay_out)
        report["overlay_path"] = str(overlay_out)

    return report


def render_smoke_stills(
    out_dir=Path("/tmp"),
    shots=None,
    modified_only=True,
    base_ref=None,
    timeout=DEFAULT_SHOT_RENDER_TIMEOUT,
    workers: int = 1,
    media_dir: str | Path | None = None,
):
    """Render fast 720p smoke-test stills.

    By default (modified_only=True), renders ONLY shots modified in git diff and skips
    untouched shots. Pass explicit `shots` to render only specific shot class(es), or
    `modified_only=False` to render all DEFAULT_SMOKE_TARGETS. Supports bounded parallel
    execution (`workers > 1`) with isolated per-target `--media_dir` directories.
    """
    if workers < 1:
        raise ValueError(f"workers must be >= 1, got {workers}")
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    targets = resolve_smoke_targets(shots=shots, modified_only=modified_only, base_ref=base_ref)
    if not targets:
        print("[build_video] No modified shots detected; skipping untouched smoke renders.")
        return []

    def _render_target(target: tuple[str, str, str]) -> Path:
        fname, cls_name, out_name = target
        if media_dir is not None:
            m_dir = Path(media_dir)
            cmd = [
                sys.executable, "-m", "manim", "render", "-s",
                "-r", "1280,720", "--format", "png",
                "--media_dir", str(m_dir),
                str(REPO_ROOT / fname), cls_name,
            ]
            subprocess.run(cmd, cwd=str(REPO_ROOT), check=True, timeout=timeout)
            imgs = sorted(m_dir.rglob(f"{cls_name}*.png"), key=lambda p: p.stat().st_mtime, reverse=True)
            if not imgs:
                raise FileNotFoundError(f"Smoke PNG not found for {cls_name}")
            dest = out_dir / out_name
            _atomic_copy_file(imgs[0], dest)
            return dest

        if workers > 1:
            with tempfile.TemporaryDirectory(prefix=f"manim_smoke_{cls_name}_") as tmp_dir:
                m_dir = Path(tmp_dir)
                cmd = [
                    sys.executable, "-m", "manim", "render", "-s",
                    "-r", "1280,720", "--format", "png",
                    "--media_dir", str(m_dir),
                    str(REPO_ROOT / fname), cls_name,
                ]
                subprocess.run(cmd, cwd=str(REPO_ROOT), check=True, timeout=timeout)
                imgs = sorted(m_dir.rglob(f"{cls_name}*.png"), key=lambda p: p.stat().st_mtime, reverse=True)
                if not imgs:
                    raise FileNotFoundError(f"Smoke PNG not found for {cls_name}")
                dest = out_dir / out_name
                _atomic_copy_file(imgs[0], dest)
                return dest

        cmd = [
            sys.executable, "-m", "manim", "render", "-s",
            "-r", "1280,720", "--format", "png",
            str(REPO_ROOT / fname), cls_name,
        ]
        subprocess.run(cmd, cwd=str(REPO_ROOT), check=True, timeout=timeout)
        imgs = sorted(MEDIA_DIR.rglob(f"{cls_name}*.png"), key=lambda p: p.stat().st_mtime, reverse=True)
        if not imgs:
            raise FileNotFoundError(f"Smoke PNG not found for {cls_name}")
        dest = out_dir / out_name
        _atomic_copy_file(imgs[0], dest)
        return dest

    return _run_batch_parallel(targets, _render_target, workers=workers, key_fn=lambda t: t[1])


# ---------------------------------------------------------------------------
# Native 9:16 Vertical Shorts & Delivery Packaging Wiring
# ---------------------------------------------------------------------------

def build_native_short_cmd(
    scene_name: str = DEFAULT_SHORT_SCENE,
    *,
    resolution: str = "1080,1920",
    fps: int = 30,
    repo_root: str | Path = REPO_ROOT,
    media_dir: str | Path | None = None,
) -> list[str]:
    """Build a Manim command to render directly from the native 9:16 `shorts/` package.
    Accepts catalog slugs (`short01_cash_vs_tech`), `short_id`s (`short01`), or class names."""
    root = Path(repo_root)
    scene_file = root / "videos" / "iraq-digital-govt" / "shorts" / "scene.py"
    if not scene_file.is_file():
        scene_file = root / "shorts" / "scene.py"
    resolved_cls = str(scene_name)
    try:
        _, resolved_cls, _ = resolve_short_entry(scene_name)
    except KeyError:
        resolved_cls = str(scene_name)
    cmd = [
        sys.executable,
        "-m",
        "manim",
        "render",
        "-r",
        str(resolution),
        "--fps",
        str(int(fps)),
    ]
    if media_dir is not None:
        cmd.extend(["--media_dir", str(media_dir)])
    cmd.extend([str(scene_file), str(resolved_cls)])
    return cmd


def render_native_short(
    scene_name: str = DEFAULT_SHORT_SCENE,
    *,
    out_path: str | Path | None = None,
    resolution: str = "1080,1920",
    fps: int = 30,
    timeout: float = DEFAULT_CHAPTER_RENDER_TIMEOUT,
    repo_root: str | Path = REPO_ROOT,
    media_dir: str | Path | None = None,
) -> Path:
    """Render a native 9:16 vertical Short directly from `shorts/scene.py` without `--video`.
    Resolves catalog slugs, `short_id`s, or class names cleanly."""
    root = Path(repo_root)
    scene_file = root / "videos" / "iraq-digital-govt" / "shorts" / "scene.py"
    if not scene_file.is_file():
        scene_file = root / "shorts" / "scene.py"
    if not scene_file.is_file():
        raise FileNotFoundError(f"Native 9:16 Shorts scene file not found: {scene_file}")

    resolved_cls = str(scene_name)
    try:
        _, resolved_cls, _ = resolve_short_entry(scene_name)
    except KeyError:
        resolved_cls = str(scene_name)

    cmd = build_native_short_cmd(
        scene_name=resolved_cls,
        resolution=resolution,
        fps=fps,
        repo_root=root,
        media_dir=media_dir,
    )
    print(f"[build_video] running native 9:16 short: {' '.join(cmd)}")
    subprocess.run(cmd, cwd=str(root), check=True, timeout=timeout)

    media_root = Path(media_dir) if media_dir is not None else (root / "media")
    rendered = _expected_manim_video_path(
        media_root,
        scene_file,
        resolved_cls,
        _manim_quality_dir(resolution=resolution, fps=fps),
    )
    if out_path is not None:
        return _atomic_copy_file(rendered, out_path)
    return rendered


def export_all_shorts(
    *,
    out_dir: str | Path = DELIVER_DIR,
    captions_dir: str | Path = DELIVER_DIR,
    is_4k: bool = False,
    captions_only: bool = False,
    language: str = "ar",
    timeout: float = DEFAULT_CHAPTER_RENDER_TIMEOUT,
    repo_root: str | Path = REPO_ROOT,
    workers: int = 1,
) -> list[dict[str, Any]]:
    """Batch-export all 5 cataloged Shorts with per-Short isolated caption files
    (`deliver/captions_short_<slug>.ar.{srt,vtt}`) and native 9:16 videos."""
    if workers < 1:
        raise ValueError(f"workers must be >= 1, got {workers}")
    _ensure_repo_root_import_order()
    from shorts.scene import SHORTS_CATALOG

    res_str = "2160,3840" if is_4k else "1080,1920"
    fps_val = 60 if is_4k else 30
    w_tag = "2160x3840" if is_4k else "1080x1920"
    out_root = Path(out_dir)
    cap_root = Path(captions_dir)
    out_root.mkdir(parents=True, exist_ok=True)
    cap_root.mkdir(parents=True, exist_ok=True)
    render_sig_params = inspect.signature(render_native_short).parameters

    def _export_one(item: tuple[str, Any]) -> dict[str, Any]:
        slug, entry = item
        cls_name = entry.scene_cls.__name__
        srt_path, vtt_path, n_cues, problems = generate_short_captions(
            scene_name=slug,
            out_dir=cap_root,
            language=language,
            isolated=True,
        )
        if problems:
            raise ValueError(
                f"Short {slug} caption validation failed ({len(problems)} issues): {problems[:3]}"
            )
        video_path: Path | None = None
        if not captions_only:
            video_dest = out_root / f"{slug}_{w_tag}.mp4"
            call_kwargs: dict[str, Any] = {
                "scene_name": slug,
                "out_path": video_dest,
                "resolution": res_str,
                "fps": fps_val,
                "timeout": timeout,
                "repo_root": repo_root,
            }
            if workers > 1 and "media_dir" in render_sig_params:
                with tempfile.TemporaryDirectory(prefix=f"manim_short_{slug}_") as tmp_dir:
                    call_kwargs["media_dir"] = Path(tmp_dir)
                    video_path = render_native_short(**call_kwargs)
            else:
                video_path = render_native_short(**call_kwargs)
        return {
            "slug": slug,
            "short_id": entry.short_id,
            "scene_class": cls_name,
            "srt": srt_path,
            "vtt": vtt_path,
            "cues": n_cues,
            "video": video_path,
        }

    return _run_batch_parallel(
        list(SHORTS_CATALOG.items()),
        _export_one,
        workers=workers,
        key_fn=lambda item: item[0],
    )


def discover_short_sfx_timeline(
    scene_or_slug: str,
    *,
    repo_root: str | Path = REPO_ROOT,
) -> Path | None:
    """Auto-discover an exported Short SFX cue timeline (`build/sfx-<slug>.timeline.json`)."""
    root = Path(repo_root)
    bdir = root / "build"
    candidates: list[Path] = []
    try:
        slug, cls_name, _ = resolve_short_entry(scene_or_slug)
        candidates.append(bdir / f"sfx-{slug}.timeline.json")
        candidates.append(bdir / f"sfx-{cls_name.lower()}.timeline.json")
    except KeyError:
        candidates.append(bdir / f"sfx-{str(scene_or_slug).lower()}.timeline.json")
    for cand in candidates:
        if cand.is_file() and cand.stat().st_size > 0:
            return cand
    return None


def master_single_short(
    scene_name: str = DEFAULT_SHORT_SCENE,
    *,
    out_path: str | Path | None = None,
    resolution: str = "1080,1920",
    fps: int = 30,
    timeout: float = DEFAULT_CHAPTER_RENDER_TIMEOUT,
    repo_root: str | Path = REPO_ROOT,
    voice_path: str | Path | None = None,
    music_path: str | Path | None = None,
    timeline_path: str | Path | None = None,
    export_captions: bool = True,
    burn_captions: bool = False,
    captions_out_dir: str | Path | None = None,
) -> Path:
    """Render a single native 9:16 Short, export canonical AR+EN captions, auto-discover
    its exported cue timeline (frame-1 audio hook, SFX, loop risers), and master to
    -14.0 LUFS / -1.0 dBTP / BT.709 (NEVER silent)."""
    root = Path(repo_root)
    cap_dir = Path(captions_out_dir) if captions_out_dir is not None else (root / "deliver")
    cap_dir.mkdir(parents=True, exist_ok=True)
    slug, cls_name = resolve_short_scene_name(scene_name)
    res_parts = [int(p.strip()) for p in str(resolution).split(",")]
    width, height = (res_parts[0], res_parts[1]) if len(res_parts) == 2 else (1080, 1920)
    res_tag = f"{width}x{height}"

    ar_srt: Path | None = None
    if export_captions:
        srt_p, _vtt_p, _n, _probs = generate_short_captions(
            scene_name=slug,
            out_dir=cap_dir,
            language="ar",
            isolated=True,
        )
        ar_srt = Path(srt_p)
        try:
            from pipeline import localization_and_publish as lp_mod
            if hasattr(lp_mod, "export_short_en_captions"):
                lp_mod.export_short_en_captions(
                    ar_srt_path=ar_srt,
                    en_srt_path=cap_dir / f"captions_short_{slug}.en.srt",
                    en_vtt_path=cap_dir / f"captions_short_{slug}.en.vtt",
                )
        except Exception as exc:
            print(f"[build_video] warning: Short EN caption export skipped ({exc})")

    final_dest = Path(out_path) if out_path is not None else (root / "deliver" / "shorts" / f"{slug}_{res_tag}.mp4")
    final_dest.parent.mkdir(parents=True, exist_ok=True)

    rendered = render_native_short(
        scene_name=scene_name,
        out_path=out_path,
        resolution=resolution,
        fps=fps,
        timeout=timeout,
        repo_root=root,
    )
    rendered_path = Path(rendered)
    if not rendered_path.is_file():
        return rendered_path
    src_for_master = rendered_path
    if rendered_path.resolve() == final_dest.resolve():
        raw_dest = final_dest.parent / f"{final_dest.stem}_raw.mp4"
        shutil.move(str(rendered_path), str(raw_dest))
        src_for_master = raw_dest
    resolved_tl = (
        Path(timeline_path)
        if timeline_path is not None
        else discover_short_sfx_timeline(slug, repo_root=root)
    )
    srt_for_burn = ar_srt if burn_captions else None
    return audio_master.render_vertical_short(
        src_for_master,
        final_dest,
        subtitles_srt=srt_for_burn,
        width=width,
        height=height,
        audio_path=voice_path,
        timeline_path=resolved_tl,
        music_path=music_path,
    )


def render_all_shorts(
    *,
    out_dir: str | Path = DELIVER_DIR / "shorts",
    resolution: str = "1080,1920",
    fps: int = 30,
    timeout: float = DEFAULT_CHAPTER_RENDER_TIMEOUT,
    repo_root: str | Path = REPO_ROOT,
    master_audio: bool = False,
    export_captions: bool = False,
    burn_captions: bool = False,
    captions_out_dir: str | Path | None = None,
    voice_map: dict[str, str | Path] | None = None,
    music_path: str | Path | None = None,
    workers: int = 1,
) -> dict[str, Path]:
    """Batch-render all 5 cataloged native 9:16 Shorts from `shorts.scene.SHORTS_CATALOG`.

    When `export_captions=True`, also exports canonical Arabic and English captions per Short.
    When `master_audio=True`, auto-discovers each Short's exported cue timeline and runs
    `-14.0 LUFS` / `-1.0 dBTP` / BT.709 mastering via `audio_master.render_vertical_short`
    (synthesizing frame-1 hook + SFX + loop risers even when no voiceover is supplied)
    with optional caption burn-in (`burn_captions=True`). Supports bounded parallel execution
    (`workers > 1`) with isolated per-Short `--media_dir` directories.
    """
    if workers < 1:
        raise ValueError(f"workers must be >= 1, got {workers}")
    _ensure_repo_root_import_order()
    from shorts.scene import SHORTS_CATALOG

    dest_dir = Path(out_dir)
    dest_dir.mkdir(parents=True, exist_ok=True)
    cap_dir = Path(captions_out_dir) if captions_out_dir is not None else (Path(repo_root) / "deliver")
    res_parts = [int(p.strip()) for p in str(resolution).split(",")]
    width, height = (res_parts[0], res_parts[1]) if len(res_parts) == 2 else (1080, 1920)
    res_tag = f"{width}x{height}"

    caption_ar_map: dict[str, Path] = {}
    if export_captions:
        ar_batch = generate_all_short_captions(out_dir=cap_dir)
        for slug, (srt_p, _vtt_p, _n, _probs) in ar_batch.items():
            caption_ar_map[slug] = Path(srt_p)
        try:
            from pipeline import localization_and_publish as lp_mod
            if hasattr(lp_mod, "export_short_en_captions"):
                for slug, ar_srt in caption_ar_map.items():
                    lp_mod.export_short_en_captions(
                        ar_srt_path=ar_srt,
                        en_srt_path=cap_dir / f"captions_short_{slug}.en.srt",
                        en_vtt_path=cap_dir / f"captions_short_{slug}.en.vtt",
                    )
        except Exception as exc:
            print(f"[build_video] warning: Shorts EN caption export skipped ({exc})")

    render_sig_params = inspect.signature(render_native_short).parameters

    def _render_one(item: tuple[str, Any]) -> tuple[str, Path]:
        slug, entry = item
        raw_target = dest_dir / (f"{slug}_{res_tag}_raw.mp4" if master_audio else f"{slug}_{res_tag}.mp4")
        call_kwargs: dict[str, Any] = {
            "scene_name": entry.scene_cls.__name__,
            "out_path": raw_target,
            "resolution": resolution,
            "fps": fps,
            "timeout": timeout,
            "repo_root": repo_root,
        }
        if workers > 1 and "media_dir" in render_sig_params:
            with tempfile.TemporaryDirectory(prefix=f"manim_short_{slug}_") as tmp_dir:
                call_kwargs["media_dir"] = Path(tmp_dir)
                rendered = render_native_short(**call_kwargs)
        else:
            rendered = render_native_short(**call_kwargs)
        if master_audio:
            final_target = dest_dir / f"{slug}_{res_tag}.mp4"
            srt_for_burn = caption_ar_map.get(slug) if burn_captions else None
            if srt_for_burn is None and burn_captions:
                cand_srt = cap_dir / f"captions_short_{slug}.ar.srt"
                if cand_srt.is_file():
                    srt_for_burn = cand_srt
            voice_p = (voice_map or {}).get(slug)
            short_tl = discover_short_sfx_timeline(slug, repo_root=repo_root)
            out_p = audio_master.render_vertical_short(
                rendered,
                final_target,
                subtitles_srt=srt_for_burn,
                width=width,
                height=height,
                audio_path=voice_p,
                timeline_path=short_tl,
                music_path=music_path,
            )
            return slug, out_p
        return slug, rendered

    pairs = _run_batch_parallel(
        list(SHORTS_CATALOG.items()),
        _render_one,
        workers=workers,
        key_fn=lambda item: item[0],
    )
    return dict(pairs)


def build_localization_cmd(
    *,
    repo_root: str | Path = REPO_ROOT,
    export_en_captions: bool = True,
    validate_kit: bool = True,
    verify_vp9_video: str | Path | None = None,
) -> list[str]:
    """Construct the `pipeline/localization_and_publish.py` invocation command."""
    root = Path(repo_root)
    script = root / "pipeline" / "localization_and_publish.py"
    cmd = [sys.executable, str(script)]
    if export_en_captions:
        cmd.append("--export-en-captions")
    if validate_kit:
        cmd.append("--validate-kit")
    if verify_vp9_video is not None:
        cmd.extend(["--verify-vp9", str(verify_vp9_video)])
    return cmd


def run_localization_and_publish(
    *,
    repo_root: str | Path = REPO_ROOT,
    export_en_captions: bool = True,
    validate_kit: bool = True,
    verify_vp9_video: str | Path | None = None,
    timeout: float = DEFAULT_PACKAGE_TIMEOUT,
) -> bool:
    """Run `pipeline/localization_and_publish.py` if present, enforcing explicit `timeout=`."""
    root = Path(repo_root)
    script = root / "pipeline" / "localization_and_publish.py"
    if not script.is_file():
        return False
    cmd = build_localization_cmd(
        repo_root=root,
        export_en_captions=export_en_captions,
        validate_kit=validate_kit,
        verify_vp9_video=verify_vp9_video,
    )
    if len(cmd) == 2:
        return False
    print(f"[build_video] running localization/publish: {' '.join(cmd)}")
    subprocess.run(cmd, cwd=str(root), check=True, timeout=timeout)
    return True


DEFAULT_DUBBING_STEMS_DIR = DELIVER_DIR / "dubbing_stems"


def discover_default_package_files(
    *,
    repo_root: str | Path = REPO_ROOT,
    extra_files: list[str | Path] | None = None,
) -> list[Path]:
    """Collect complete release bundle artifacts: captions (AR+EN + per-Short), metadata,
    3-variant thumbnails + manifest, rendered Shorts, dubbing stems, and optional video."""
    root = Path(repo_root)
    deliver = root / "deliver"
    reserved_names = {"checksums.sha256", "manifest.json"}
    candidates: list[Path] = []
    for rel in (
        "captions.ar.srt",
        "captions.ar.vtt",
        "captions.en.srt",
        "captions.en.vtt",
        "captions_short.ar.srt",
        "captions_short.ar.vtt",
        "captions_short.en.srt",
        "captions_short.en.vtt",
        "metadata_seo.md",
        "localization_manifest.json",
        "analytics_cadence.json",
        "engagement_kit.md",
    ):
        p = deliver / rel
        if p.is_file():
            candidates.append(p)
    # Include all per-Short AR and EN caption files (captions_short_<slug>.{ar,en}.{srt,vtt})
    if deliver.is_dir():
        for short_cap in sorted(
            list(deliver.glob("captions_short_*.srt")) + list(deliver.glob("captions_short_*.vtt"))
        ):
            if short_cap.is_file() and short_cap not in candidates:
                candidates.append(short_cap)
    # Include 3-variant thumbnails + unified A/B/C thumbnail manifest
    thumbs_dir = deliver / "thumbnails"
    if thumbs_dir.is_dir():
        for png in sorted(thumbs_dir.glob("*.png")):
            if png.is_file() and png.name not in reserved_names and png not in candidates:
                candidates.append(png)
        thumb_manifest = thumbs_dir / "manifest.json"
        if thumb_manifest.is_file() and thumb_manifest not in candidates:
            candidates.append(thumb_manifest)
    # Include rendered Shorts MP4s
    shorts_dir = deliver / "shorts"
    if shorts_dir.is_dir():
        for short_mp4 in sorted(shorts_dir.glob("*.mp4")):
            if short_mp4.is_file() and short_mp4.name not in reserved_names and short_mp4 not in candidates:
                candidates.append(short_mp4)
    # Include dubbing stems from canonical deliver/dubbing_stems/ (and legacy deliver/stems/)
    for stems_dir in (deliver / "dubbing_stems", deliver / "stems"):
        if stems_dir.is_dir():
            for stem_file in sorted(list(stems_dir.glob("*.wav")) + [stems_dir / "stems_manifest.json"]):
                if stem_file.is_file() and stem_file.name not in reserved_names and stem_file not in candidates:
                    candidates.append(stem_file)
    for f in extra_files or ():
        fp = Path(f)
        if fp.is_file() and fp.name not in reserved_names and fp not in candidates:
            candidates.append(fp)
    return candidates


def build_package_delivery_cmd(
    out_dir: str | Path,
    files: Sequence[str | Path],
    *,
    chapters: str | Path | None = None,
    metadata: str | Path | None = None,
    sources: str | Path | None = None,
    qc_json: str | Path | None = None,
    meta: dict[str, str] | None = None,
    repo_root: str | Path = REPO_ROOT,
) -> list[str]:
    """Construct the full `template/scripts/package_delivery.py` command wiring
    `--chapters`, `--metadata`, `--sources`, `--qc`, and `--meta`."""
    root = Path(repo_root)
    script = root / "template" / "scripts" / "package_delivery.py"
    if not script.is_file():
        script = REPO_ROOT / "template" / "scripts" / "package_delivery.py"
    reserved_names = {
        Path(p).name for p in (metadata, sources) if p is not None
    }
    filtered_files: list[str] = []
    seen_names: set[str] = set()
    for f in files:
        fp = Path(f)
        effective_name = "thumbnails_manifest.json" if (fp.name == "manifest.json" and fp.parent.name == "thumbnails") else fp.name
        if effective_name in reserved_names or effective_name in seen_names:
            continue
        seen_names.add(effective_name)
        filtered_files.append(str(f))

    cmd = [
        sys.executable,
        str(script),
        "--out",
        str(out_dir),
        "--files",
        *filtered_files,
    ]
    if chapters is not None:
        cmd.extend(["--chapters", str(chapters)])
    if metadata is not None:
        cmd.extend(["--metadata", str(metadata)])
    if sources is not None:
        cmd.extend(["--sources", str(sources)])
    if qc_json is not None:
        cmd.extend(["--qc", str(qc_json)])
    for k, v in (meta or {}).items():
        cmd.extend(["--meta", f"{k}={v}"])
    return cmd


def run_delivery_packaging(
    out_dir: str | Path,
    files: list[str | Path] | None = None,
    *,
    chapters: str | Path | None = None,
    metadata: str | Path | None = None,
    sources: str | Path | None = None,
    qc_json: str | Path | None = None,
    meta: dict[str, str] | None = None,
    run_localization: bool = True,
    verify_vp9_video: str | Path | None = None,
    repo_root: str | Path = REPO_ROOT,
    timeout: float = DEFAULT_PACKAGE_TIMEOUT,
) -> Path:
    """Wire localization/publish verification (if present) + `package_delivery.py` bundling
    with chapters, metadata, sources, thumbnails, captions, and dubbing stems."""
    root = Path(repo_root)
    if run_localization:
        run_localization_and_publish(
            repo_root=root,
            export_en_captions=True,
            validate_kit=True,
            verify_vp9_video=verify_vp9_video,
            timeout=timeout,
        )

    explicit_files = files is not None and len(files) > 0
    auto_mode = not explicit_files
    package_files = (
        [Path(f) for f in files]
        if explicit_files
        else discover_default_package_files(
            repo_root=root,
            extra_files=[verify_vp9_video] if verify_vp9_video else None,
        )
    )
    if not package_files:
        raise ValueError("No deliverable files found to package")

    resolved_chapters = Path(chapters) if chapters is not None else None
    resolved_metadata = Path(metadata) if metadata is not None else None
    resolved_sources = Path(sources) if sources is not None else None

    if auto_mode:
        default_meta = root / "deliver" / "metadata_seo.md"
        default_loc = root / "deliver" / "localization_manifest.json"
        default_sources = root / "plan" / "sources.json"
        if resolved_chapters is None:
            if default_meta.is_file():
                resolved_chapters = default_meta
            elif default_loc.is_file():
                resolved_chapters = default_loc
        if resolved_metadata is None and default_meta.is_file():
            resolved_metadata = default_meta
        if resolved_sources is None and default_sources.is_file():
            resolved_sources = default_sources

    # Deduplicate files that are passed via dedicated --metadata / --sources flags,
    # and exclude 25s short-form captions when validating against long-form chapters.
    excluded_names: set[str] = set()
    if resolved_metadata is not None:
        excluded_names.add(resolved_metadata.name)
    if resolved_sources is not None:
        excluded_names.add(resolved_sources.name)
    filtered_files: list[Path] = []
    for fp in package_files:
        if fp.name in excluded_names:
            continue
        if auto_mode and resolved_chapters is not None and fp.name.startswith("captions_short"):
            continue
        filtered_files.append(fp)

    pkg_kwargs: dict[str, Any] = {
        "out_dir": out_dir,
        "files": filtered_files or package_files,
        "qc_json": qc_json,
        "meta": meta,
        "timeout": timeout,
    }
    pkg_sig = inspect.signature(audio_master.package_release)
    has_var_kw = any(p.kind == inspect.Parameter.VAR_KEYWORD for p in pkg_sig.parameters.values())
    if resolved_chapters is not None and ("chapters" in pkg_sig.parameters or has_var_kw):
        pkg_kwargs["chapters"] = resolved_chapters
    if resolved_metadata is not None and ("metadata" in pkg_sig.parameters or has_var_kw):
        pkg_kwargs["metadata"] = resolved_metadata
    if resolved_sources is not None and ("sources" in pkg_sig.parameters or has_var_kw):
        pkg_kwargs["sources"] = resolved_sources

    return audio_master.package_release(**pkg_kwargs)


def main(argv: list[str] | None = None):
    parser = argparse.ArgumentParser(description="Build & assemble the 14-chapter Manim video pipeline.")
    parser.add_argument("--preflight", action="store_true", help="Run environment, font, WCAG, script & asset preflight.")
    parser.add_argument("--preflight-json", action="store_true", help="Emit preflight report as JSON.")
    parser.add_argument("--skip-preflight", action="store_true", help="Skip automatic preflight before full builds.")
    parser.add_argument("--captions", action="store_true", help="Generate Arabic SRT/WebVTT captions.")
    parser.add_argument("--short-captions", action="store_true", help="Generate vertical Shorts/Reels captions (<=28 CPL).")
    parser.add_argument("--align", metavar="WORDS_JSON", help="Align Iraqi voiceover word timestamps -> build/ledger.json + chapter cues.")
    parser.add_argument("--alignment", metavar="MANIFEST_JSON", help="Pass verified alignment manifest JSON to chapter renders.")
    parser.add_argument("--audio-duration", type=float, help="Optional audio duration (seconds) for --align.")
    parser.add_argument("--sfx-timeline", action="store_true", help="Merge real per-chapter SFX timelines into build/sfx.timeline.json.")
    parser.add_argument("--finalize", action="store_true", help="Loudness-normalize & mux voiceover + SFX onto rendered video.")
    parser.add_argument("--dubbing-stems", "--export-stems", dest="export_stems", action="store_true", help="Export 48 kHz 24-bit stereo WAV dubbing stems (dialogue, SFX, M&E).")
    parser.add_argument("--stems-dir", help="Output directory for --dubbing-stems/--export-stems (defaults to --out or deliver/stems).")
    parser.add_argument("--video", help="Input video for --finalize, --dubbing-stems reference, --localize/--package VP9 check, --frame, or legacy --short fallback.")
    parser.add_argument("--voice", help="Input Iraqi voiceover WAV/M4A for --finalize or --dubbing-stems/--export-stems.")
    parser.add_argument("--music", help="Optional music bed for --finalize or --dubbing-stems/--export-stems (auto-ducked under voice).")
    parser.add_argument("--timeline", help="Optional SFX timeline JSON for --finalize or --dubbing-stems/--export-stems.")
    parser.add_argument("--standard", choices=["youtube", "short", "ebu", "atsc"], default="youtube", help="Loudness target.")
    parser.add_argument("--codec", choices=["h264", "prores"], default="h264", help="Master codec (h264 delivery or prores archive).")
    parser.add_argument("--mezzanine-codec", choices=list(audio_master.MEZZANINE_CODECS), default="ffv1", help="Lossless mezzanine codec for master concat.")
    parser.add_argument("--out", help="Output path for --finalize, --dubbing-stems, --short, --short-all, --frame, or --package.")
    parser.add_argument(
        "--short",
        nargs="?",
        const="__DEFAULT__",
        default=None,
        metavar="SLUG|all",
        help="Render native 9:16 vertical Short from shorts/ (optional catalog slug/id/class or 'all'; or legacy crop fallback if --video is given).",
    )
    parser.add_argument("--short-4k", action="store_true", help="Render native 9:16 vertical Short at 2160x3840 @ 60fps.")
    parser.add_argument("--short-all", action="store_true", help="Batch-render all 5 cataloged native 9:16 Shorts (or batch-export all 5 captions with --short-captions).")
    parser.add_argument("--short-scene", default=DEFAULT_SHORT_SCENE, help="Native 9:16 Shorts catalog slug, short_id, or scene class in shorts/scene.py.")
    parser.add_argument("--localize", action="store_true", help="Run pipeline/localization_and_publish.py (EN captions, kit validation, optional VP9 check).")
    parser.add_argument("--package", action="store_true", help="Bundle final deliverables with SHA-256 checksums, chapters, metadata & sources via package_delivery.py.")
    parser.add_argument("--package-files", nargs="+", help="Explicit file list to bundle with --package.")
    parser.add_argument("--chapters", help="Optional chapters source (metadata_seo.md / localization_manifest.json / chapters.txt) for --package.")
    parser.add_argument("--metadata", help="Optional metadata file (e.g. deliver/metadata_seo.md) for --package.")
    parser.add_argument("--sources", help="Optional sources JSON (e.g. plan/sources.json) for --package.")
    parser.add_argument("--qc-json", help="Optional qc.json path to embed in --package manifest.")
    parser.add_argument("--smoke", action="store_true", help="Render smoke-test PNG stills to /tmp (modified shots only by default).")
    parser.add_argument("--shots", action="append", help="Render ONLY specified shot class(es) (comma-separated or repeated).")
    parser.add_argument("--section", help="Render targeted section or shot group (e.g. S01Hook, ch01).")
    parser.add_argument("--modified-only", action="store_true", help="Render ONLY shots modified in git diff (default for --smoke; also filters --preview/--draft).")
    parser.add_argument("--all-smoke", action="store_true", help="Render all default smoke stills even if unmodified.")
    parser.add_argument("--base-ref", help="Optional git ref (e.g. HEAD, origin/main, HEAD~1) for modified-shot detection.")
    parser.add_argument("--draft", action="store_true", help="Render fast 480p15 draft preview.")
    parser.add_argument("--watch", action="store_true", help="Poll watched .py files and hot re-render on save.")
    parser.add_argument("--watch-interval", type=float, default=0.5, help="Polling interval in seconds for --watch (default: 0.5).")
    parser.add_argument("--frame", help="Extract exact frame index (N) or timestamp (e.g. 2.5s / 00:02.5) from --video.")
    parser.add_argument("--layout-overlay", action="store_true", help="Draw SMPTE 80%% / 9:16 safe-zone overlays onto --frame output.")
    parser.add_argument("--visual-diff", "--diff", dest="visual_diff", metavar="BASELINE_PNG", help="Compute pixel-level visual diff against BASELINE_PNG for --frame.")
    parser.add_argument("--diff-threshold", "--visual-diff-threshold", dest="diff_threshold", type=float, default=None, help="Fail with exit code 1 if visual diff MAE exceeds this threshold.")
    parser.add_argument("--burn-captions", "--short-burn-captions", dest="burn_captions", action="store_true", help="Burn canonical Arabic captions onto batch-rendered Shorts.")
    parser.add_argument("--dry-run", action="store_true", help="Print planned pipeline actions as JSON without invoking Manim or FFmpeg.")
    parser.add_argument("--log-level", default="INFO", choices=("DEBUG", "INFO", "WARNING", "ERROR"), help="Logging verbosity level (default: INFO).")
    parser.add_argument("--preview", action="store_true", help="Render 720p30 preview video.")
    parser.add_argument("--master", action="store_true", help="Render 4K60 master video (lossless mezzanine + merged chapter SFX).")
    parser.add_argument("--chapter", type=int, help="Render only this chapter number (1..14).")
    parser.add_argument("--workers", type=int, default=1, help="Parallel worker count for chapters, shots, smoke stills, and batch Shorts (default: 1).")
    parser.add_argument("--resume", action="store_true", help="Skip already-rendered chapters whose content hash matches.")
    args = parser.parse_args(argv)

    logging.basicConfig(level=getattr(logging, args.log_level, logging.INFO), format="[%(levelname)s] %(message)s")

    if args.dry_run:
        plan = {
            "dry_run": True,
            "log_level": args.log_level,
            "mode": "master" if args.master else ("draft" if args.draft else ("preview" if (args.preview or args.watch) else None)),
            "watch": bool(args.watch),
            "chapter": args.chapter,
            "shots": parse_shot_list(args.shots),
            "short_all": bool(args.short_all),
            "burn_captions": bool(args.burn_captions),
            "workers": args.workers,
            "stems_dir": args.stems_dir or str(DEFAULT_DUBBING_STEMS_DIR),
            "package": bool(args.package),
            "frame": args.frame,
            "visual_diff": args.visual_diff,
            "diff_threshold": args.diff_threshold,
        }
        print(json.dumps(plan, ensure_ascii=False, indent=2))
        return

    short_target_is_all = isinstance(args.short, str) and args.short.strip().lower() == "all"
    short_all_requested = bool(args.short_all or short_target_is_all)
    if isinstance(args.short, str) and args.short not in ("", "__DEFAULT__") and not short_target_is_all:
        effective_short_scene = args.short.strip()
    else:
        effective_short_scene = args.short_scene

    if args.preflight or args.preflight_json:
        report = run_preflight()
        if args.preflight_json:
            print(json.dumps(report, ensure_ascii=False, indent=2))
        else:
            print(format_preflight_report(report))
        if report["status"] != "PASS":
            sys.exit(1)

    if args.captions:
        srt, vtt, n_cues, problems = generate_captions()
        print(f"[build_video] captions: {n_cues} cues -> {srt.name}, {vtt.name} (violations={len(problems)})")
        if problems:
            for idx, msg in problems[:10]:
                print(f"  cue {idx}: {msg}")
            sys.exit(1)

    if args.short_captions:
        if short_all_requested:
            batch = generate_all_short_captions()
            all_problems: list[tuple[str, int, str]] = []
            for slug, (srt, vtt, n_cues, problems) in batch.items():
                print(
                    f"[build_video] short captions ({slug}): {n_cues} cues -> "
                    f"{srt.name}, {vtt.name} (violations={len(problems)})"
                )
                for idx, msg in problems:
                    all_problems.append((slug, idx, msg))
            if all_problems:
                for slug, idx, msg in all_problems[:10]:
                    print(f"  {slug} cue {idx}: {msg}")
                sys.exit(1)
        else:
            srt, vtt, n_cues, problems = generate_short_captions(scene_name=effective_short_scene)
            print(
                f"[build_video] short captions ({effective_short_scene}): {n_cues} cues -> "
                f"{srt.name}, {vtt.name} (violations={len(problems)})"
            )
            if problems:
                for idx, msg in problems[:10]:
                    print(f"  cue {idx}: {msg}")
                sys.exit(1)

    if args.align:
        manifest, manifest_path, out_ledger = build_chapter_alignment_manifest(
            args.align, audio_duration=args.audio_duration,
        )
        print(
            f"[build_video] aligned {len(manifest['chapters'])} chapters -> "
            f"{manifest_path.name}, {out_ledger.name}"
        )

    if args.sfx_timeline:
        payload, out_tl = build_master_sfx_timeline()
        print(f"[build_video] sfx timeline (merged real chapters): {len(payload['sounds'])} cues -> {out_tl}")

    if args.smoke:
        smoke_kwargs: dict[str, Any] = {
            "shots": args.shots,
            "modified_only": not args.all_smoke,
            "base_ref": args.base_ref,
        }
        if "workers" in inspect.signature(render_smoke_stills).parameters:
            smoke_kwargs["workers"] = args.workers
        paths = render_smoke_stills(**smoke_kwargs)
        if paths:
            print(f"[build_video] smoke stills: {', '.join(str(p) for p in paths)}")

    if args.preview or args.master or args.draft or args.watch:
        mode = "master" if args.master else ("draft" if args.draft else "preview")
        explicit_shots = parse_shot_list(args.shots)
        if not explicit_shots and args.section:
            explicit_shots = resolve_section_targets(args.section)
            if not explicit_shots:
                parser.error(f"--section {args.section!r} matched no shot classes")

        def _execute_render_pass() -> None:
            if explicit_shots:
                vids = render_shots_parallel(
                    explicit_shots, mode=mode, section=args.section, workers=args.workers,
                )
                print(f"[build_video] rendered shots ({mode}): {', '.join(str(v) for v in vids)}")
            elif args.modified_only:
                mod_shots = detect_modified_shots(base_ref=args.base_ref)
                if not mod_shots:
                    print(f"[build_video] No modified shots detected; skipping untouched {mode} renders.")
                else:
                    vids = render_shots_parallel(
                        [cls_name for _, cls_name in mod_shots], mode=mode, workers=args.workers,
                    )
                    print(f"[build_video] rendered modified shots ({mode}): {', '.join(str(v) for v in vids)}")
            elif args.chapter:
                vp = render_chapter(
                    args.chapter,
                    mode=mode,
                    resume=args.resume,
                    alignment_path=args.alignment,
                )
                print(f"[build_video] rendered chapter {args.chapter} ({mode}): {vp}")
            else:
                if not args.skip_preflight:
                    ensure_preflight()
                vids = render_chapters_parallel(
                    [num for num, *_ in CHAPTERS],
                    mode=mode,
                    workers=args.workers,
                    resume=args.resume,
                    alignment_path=args.alignment,
                )
                if mode == "master":
                    ext = ".mov" if args.mezzanine_codec == "prores" else ".mkv"
                    mezz_out = BUILD_DIR / f"ministry_digital_economy_master_mezzanine{ext}"
                    concat_chapters_crossfade(
                        vids,
                        mezz_out,
                        mezzanine=True,
                        mezzanine_codec=args.mezzanine_codec,
                    )
                    merged_tl, merged_tl_path = build_master_sfx_timeline(chapter_videos=vids)
                    print(
                        f"[build_video] assembled lossless mezzanine ({args.mezzanine_codec}): "
                        f"{mezz_out} (sfx={len(merged_tl['sounds'])} cues -> {merged_tl_path.name})"
                    )
                    if args.voice:
                        final_out = Path(args.out) if args.out else (DELIVER_DIR / "ministry_digital_economy_master.mp4")
                        audio_master.finalize_master(
                            mezz_out,
                            args.voice,
                            final_out,
                            timeline_path=args.timeline or merged_tl_path,
                            music_path=args.music,
                            standard=args.standard,
                            codec=args.codec,
                            export_stems_dir=args.stems_dir if args.export_stems else None,
                        )
                        print(f"[build_video] finalized master ({args.standard}/{args.codec}): {final_out}")
                else:
                    out = DELIVER_DIR / f"ministry_digital_economy_{mode}.mp4"
                    concat_chapters_crossfade(vids, out, mezzanine=False)
                    print(f"[build_video] assembled 14 chapters ({mode}): {out}")

        if args.watch:
            try:
                _execute_render_pass()
            except Exception as exc:
                save_error_state(exc, stage="watch_initial_render")
                print(
                    f"[build_video] initial watch render failed ({type(exc).__name__}: {exc}); "
                    f"entering watch loop..."
                )
            watch_targets: list[Path] = [REPO_ROOT / "theme.py", REPO_ROOT / "arabic_text.py", REPO_ROOT / "components"]
            if args.chapter:
                match = [c for c in CHAPTERS if c[0] == args.chapter]
                if match:
                    watch_targets.append(REPO_ROOT / match[0][1])
                for sname in CHAPTER_SHOT_DEPS.get(args.chapter, ()):
                    watch_targets.append(REPO_ROOT / sname)
            elif explicit_shots:
                by_name, _ = discover_shot_classes()
                for s in explicit_shots:
                    if s in by_name:
                        watch_targets.append(REPO_ROOT / by_name[s][0])
            else:
                watch_targets.extend(sorted(REPO_ROOT.glob("shots*.py")))
            print(f"[build_video] watch mode active ({len(watch_targets)} targets, interval={args.watch_interval}s)")
            watch_and_rerender(
                watch_targets,
                lambda _changed: _execute_render_pass(),
                poll_interval=args.watch_interval,
            )
        else:
            _execute_render_pass()
    if args.frame is not None:
        if not args.video:
            parser.error("--frame requires --video (or image path via --video)")
        insp = inspect_frame(
            args.video,
            args.frame,
            out_path=args.out,
            layout_overlay=args.layout_overlay,
            visual_diff_baseline=args.visual_diff,
        )
        if args.diff_threshold is not None and insp.get("visual_diff") is not None:
            passed, actual_mae = check_visual_diff_threshold(
                insp["visual_diff"], threshold=args.diff_threshold, metric="mae"
            )
            insp["visual_diff"]["threshold"] = float(args.diff_threshold)
            insp["visual_diff"]["gate_passed"] = passed
            print(json.dumps(insp, ensure_ascii=False, indent=2))
            if not passed:
                save_error_state(
                    f"Visual diff gate failed: mae={actual_mae:.4f} > threshold={args.diff_threshold:.4f}",
                    stage="visual_diff_gate",
                )
                sys.exit(1)
        else:
            print(json.dumps(insp, ensure_ascii=False, indent=2))

    if args.finalize:
        if not args.video or not args.voice or not args.out:
            parser.error("--finalize requires --video, --voice, and --out")
        stems_target = (
            args.stems_dir or str(DEFAULT_DUBBING_STEMS_DIR)
            if args.export_stems
            else None
        )
        resolved_tl = args.timeline or audio_master.discover_sfx_timeline(BUILD_DIR)
        out = audio_master.finalize_master(
            args.video, args.voice, args.out,
            timeline_path=resolved_tl, music_path=args.music,
            standard=args.standard, codec=args.codec,
            export_stems_dir=stems_target,
            tension_ducking=True,
        )
        print(f"[build_video] finalized ({args.standard}/{args.codec}): {out}")
    elif args.export_stems and not (args.master and args.voice):
        if not args.voice:
            parser.error("--dubbing-stems/--export-stems requires --voice")
        stems_target = args.stems_dir or args.out or str(DEFAULT_DUBBING_STEMS_DIR)
        resolved_tl = args.timeline or audio_master.discover_sfx_timeline(BUILD_DIR)
        stem_res = audio_master.export_dubbing_stems(
            args.voice,
            stems_target,
            timeline_path=resolved_tl,
            music_path=args.music,
            reference_media=args.video,
            duration=args.audio_duration,
            standard=args.standard,
        )
        print(f"[build_video] exported dubbing stems -> {stem_res['out_dir']} ({stem_res['manifest_path'].name})")

    if (args.short is not None) or args.short_4k or (args.short_all and not args.short_captions):
        is_4k = bool(args.short_4k or args.master)
        if short_all_requested:
            res_str = "2160,3840" if is_4k else "1080,1920"
            fps_val = 60 if is_4k else 30
            batch_out = args.out or str(DELIVER_DIR / "shorts")
            batch_kwargs: dict[str, Any] = {
                "out_dir": batch_out,
                "resolution": res_str,
                "fps": fps_val,
            }
            sig_params = inspect.signature(render_all_shorts).parameters
            if "master_audio" in sig_params:
                batch_kwargs["master_audio"] = True
            if "export_captions" in sig_params:
                batch_kwargs["export_captions"] = True
            if args.burn_captions and "burn_captions" in sig_params:
                batch_kwargs["burn_captions"] = True
            if args.music and "music_path" in sig_params:
                batch_kwargs["music_path"] = args.music
            if "workers" in sig_params:
                batch_kwargs["workers"] = args.workers
            rendered_map = render_all_shorts(**batch_kwargs)
            print(
                f"[build_video] batch rendered & mastered {len(rendered_map)} native 9:16 Shorts "
                f"({res_str} @ {fps_val}fps, -14 LUFS cue audio, AR+EN captions, burn={bool(args.burn_captions)}) -> {batch_out}"
            )
        elif args.video:
            # Optional legacy crop/master fallback from an existing rendered video
            w, h = (2160, 3840) if is_4k else (1080, 1920)
            out = args.out or str(DELIVER_DIR / f"ministry_digital_economy_short_{w}x{h}.mp4")
            srt_short = DELIVER_DIR / "captions_short.ar.srt"
            short_tl = args.timeline or discover_short_sfx_timeline(effective_short_scene)
            out_path = audio_master.render_vertical_short(
                args.video,
                out,
                subtitles_srt=srt_short if srt_short.exists() else None,
                width=w,
                height=h,
                audio_path=args.voice,
                timeline_path=short_tl,
                music_path=args.music,
            )
            print(f"[build_video] vertical short legacy fallback ({w}x{h}): {out_path}")
        else:
            # Default: render native 9:16 Short + mux -14 LUFS cue-timeline audio + AR/EN captions
            res_str = "2160,3840" if is_4k else "1080,1920"
            fps_val = 60 if is_4k else 30
            out_path = master_single_short(
                scene_name=effective_short_scene,
                out_path=args.out,
                resolution=res_str,
                fps=fps_val,
                voice_path=args.voice,
                music_path=args.music,
                timeline_path=args.timeline,
                export_captions=True,
                burn_captions=bool(args.burn_captions),
            )
            print(f"[build_video] native 9:16 vertical short mastered ({res_str} @ {fps_val}fps, -14 LUFS): {out_path}")

    if args.localize:
        ran = run_localization_and_publish(
            export_en_captions=True,
            validate_kit=True,
            verify_vp9_video=args.video,
        )
        print(f"[build_video] localization/publish: {'completed' if ran else 'skipped (script not present)'}")

    if args.package:
        pkg_out = args.out or str(DELIVER_DIR / "release_package")
        packaged = run_delivery_packaging(
            pkg_out,
            files=args.package_files,
            chapters=args.chapters,
            metadata=args.metadata,
            sources=args.sources,
            qc_json=args.qc_json,
            run_localization=not args.localize,
            verify_vp9_video=args.video,
        )
        print(f"[build_video] packaged deliverables -> {packaged}")


if __name__ == "__main__":
    main()
