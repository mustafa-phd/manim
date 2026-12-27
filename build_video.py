#!/usr/bin/env python3
"""Unified build, preflight, alignment handoff, parallel/resumable chapter render,
captioning, assembly, and smoke-render CLI for the 14-chapter institutional Arabic
Manim pipeline.

Targets:
  python3 build_video.py --preflight                    # Environment & asset preflight gate
  python3 build_video.py --align words.json             # Forced-alignment ledger + per-chapter ASR cues
  python3 build_video.py --captions                     # Arabic SRT + WebVTT (Netflix Arabic rules)
  python3 build_video.py --smoke                        # Fast 720p smoke stills for modified shots only
  python3 build_video.py --smoke --shots S02NoLaw       # Smoke still for specific shot(s) only
  python3 build_video.py --smoke --all-smoke            # All default representative smoke stills
  python3 build_video.py --preview --modified-only      # 720p30 preview for modified shots only
  python3 build_video.py --preview --workers 4 --resume # Parallel resumable 720p30 14-chapter build
  python3 build_video.py --master --workers 4 --resume  # Parallel resumable 4K60 14-chapter master
  python3 build_video.py --chapter 1 --preview          # Single chapter render
"""
from __future__ import annotations

import argparse
import ast
import concurrent.futures
import hashlib
import importlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any, Callable

REPO_ROOT = Path(__file__).resolve().parent
SCRIPT_PATH = REPO_ROOT / "video" / "script-round36.txt"
BUILD_DIR = REPO_ROOT / "build"
DELIVER_DIR = REPO_ROOT / "deliver"
MEDIA_DIR = REPO_ROOT / "media"
MANIFEST_PATH = REPO_ROOT / "assets" / "media_manifest.json"
LOGO_PNG_PATH = REPO_ROOT / "brand" / "logo_nobg.png"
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

SHORTS_SCENE_FILE = REPO_ROOT / "shorts" / "scene.py"
DEFAULT_SHORT_SCENE = "IraqTrillionShortScene"
LOCALIZATION_SCRIPT = REPO_ROOT / "scripts" / "localization_and_publish.py"

DEFAULT_SMOKE_TARGETS = [
    ("shots01_opening.py", "S01Hook", "smoke_S01Hook.png"),
    ("shots01_opening.py", "S02NoLaw", "smoke_S02NoLaw.png"),
    ("shots13_gtmi.py", "S105Engagement25", "smoke_S105Engagement25.png"),
]

CHAPTERS = [
    (1, "anim01_opening.py", "Chapter01", "الافتتاح: الوعد والقانون والضرائب"),
    (2, "anim02_promises.py", "Chapter02", "وعود المواطن: عراق باس، بوابة أور، صفر نقد"),
    (3, "anim03_cloud.py", "Chapter03", "السحابة العراقية: تطوير أم تكرار؟"),
    (4, "anim04_money.py", "Chapter04", "حسابات التجارة الإلكترونية وضرائب التطبيقات"),
    (5, "anim05_budget.py", "Chapter05", "المقارنة بموازنة الدولة الفعلية 2025"),
    (6, "anim06_origin.py", "Chapter06", "كيف ومتى وُلدت الوزارة؟ السيرة والروايتان"),
    (7, "anim07_boycott.py", "Chapter07", "جلسة التصويت والمقاطعة وكلفة التشكيلات"),
    (8, "anim08_structure.py", "Chapter08", "هيكل الوزارة وقرار 590 واختفاء العلوم والتكنولوجيا"),
    (9, "anim09_science.py", "Chapter09", "أزمة هيئة البحث العلمي والطعن بالمحكمة الاتحادية"),
    (10, "anim10_obstacles.py", "Chapter10", "عقبات الواقع وصراع الصلاحيات والسيادة الرقمية"),
    (11, "anim11_data.py", "Chapter11", "أمن البيانات الحساسة وغياب قانون حماية البيانات"),
    (12, "anim12_supporters.py", "Chapter12", "حجة مؤيدي الوزارة وحدودها العملية"),
    (13, "anim13_gtmi.py", "Chapter13", "مؤشر البنك الدولي GTMI 2025 ومقارنة السعودية والأردن"),
    (14, "anim14_tests.py", "Chapter14", "الاختبارات الثلاثة العملية والخلاصة"),
]

CHAPTER_SHOT_DEPS = {
    1: ("shots01_opening.py",),
    2: ("shots02_promises.py",),
    3: ("shots03_cloud.py",),
    4: ("shots04_money.py",),
    5: ("shots05_budget.py", "shots04_money.py"),
    6: ("shots06_origin.py",),
    7: ("shots07_boycott.py",),
    8: ("shots08_structure.py",),
    9: ("shots09_science.py",),
    10: ("shots10_obstacles.py",),
    11: ("shots11_data.py",),
    12: ("shots12_supporters.py",),
    13: ("shots13_gtmi.py",),
    14: ("shots14_tests.py",),
}

import audio_master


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
        theme_mod = import_fn("theme")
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
            "fix": "Run `python3 theme.py` and fix failing WCAG 2.2 AA color tokens",
        })

    # 6. Canonical script (video/script-round36.txt)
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
            "fix": "Restore video/script-round36.txt before building",
        })

    # 7. Asset manifest integrity (assets/media_manifest.json)
    manifest_file = root / "assets" / "media_manifest.json"
    if not manifest_file.is_file():
        checks.append({
            "name": "manifest:assets",
            "required": True,
            "ok": False,
            "detail": f"Missing asset manifest: {manifest_file}",
            "fix": "Run `python3 media_selector.py --resolve --offline --write-manifest`",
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
                "fix": "Regenerate via `python3 media_selector.py --resolve --offline --write-manifest`",
            })

    # 8. Persistent brand logo (brand/logo_nobg.png)
    logo_file = root / "brand" / "logo_nobg.png"
    logo_ok = logo_file.is_file() and logo_file.stat().st_size > 0
    checks.append({
        "name": "brand:logo",
        "required": True,
        "ok": logo_ok,
        "detail": "brand/logo_nobg.png present" if logo_ok else f"Missing persistent logo: {logo_file}",
        "fix": "" if logo_ok else "Restore brand/logo_nobg.png",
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
    from components.sync import align_word_cues_to_words

    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    ledger, ledger_path = audio_master.align_voiceover_cues(
        words_path,
        script_path=script_path,
        audio_duration=audio_duration,
        out_ledger=out_dir / "ledger.json",
    )
    words = audio_master.align_mod.load_words(words_path)

    chapters_payload: dict[str, dict[str, Any]] = {}
    for ch_num, anim_fname, _cls_name, _title in CHAPTERS:
        ch_id = f"ch{ch_num:02d}"
        mod = importlib.import_module(Path(anim_fname).stem)
        word_cues = getattr(mod, "WORD_CUES", ())
        aligned = align_word_cues_to_words(word_cues, words)
        chapters_payload[ch_id] = aligned
        _atomic_write_text(
            out_dir / f"cues-{ch_id}-asr.json",
            json.dumps(aligned, ensure_ascii=False, indent=2),
        )

    manifest = {
        "source_words": str(Path(words_path).resolve()),
        "audio_duration": ledger["audio_duration"],
        "chapters": chapters_payload,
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


def generate_short_captions(
    scene_name: str = DEFAULT_SHORT_SCENE,
    out_dir: str | Path = DELIVER_DIR,
    language: str = "ar",
    max_cpl: int = 28,
    max_cps: float = 20.0,
):
    """Export scene-bound Shorts SRT & WebVTT captions headlessly from `shorts/scene.py`.

    Resolves `scene_name` (default `IraqTrillionShortScene`) without instantiating a Manim
    renderer, writes `captions_short.ar.srt` and `captions_short.ar.vtt`, and validates both
    files using `shorts.captions.validate_webvtt()` and `template/scripts/captions.py`
    (`max_cpl=28`, `max_cps=20`).
    """
    import importlib.util

    # Ensure repo root takes precedence over template/scripts so root `arabic_text.py` resolves
    repo_root_str = str(REPO_ROOT)
    if repo_root_str in sys.path:
        sys.path.remove(repo_root_str)
    sys.path.insert(0, repo_root_str)
    if "arabic_text" in sys.modules:
        loaded_file = Path(getattr(sys.modules["arabic_text"], "__file__", "") or "")
        if loaded_file.parent != REPO_ROOT:
            del sys.modules["arabic_text"]

    from shorts.captions import validate_webvtt
    from shorts.scene import get_short_scene

    scene_cls = get_short_scene(scene_name)
    cues = scene_cls.build_caption_cues(max_cpl=max_cpl)
    srt_text = scene_cls.export_captions_srt()
    vtt_text = scene_cls.export_captions_vtt(language=language)

    out_path = Path(out_dir)
    out_path.mkdir(parents=True, exist_ok=True)
    srt_path = _atomic_write_text(out_path / f"captions_short.{language}.srt", srt_text)
    vtt_path = _atomic_write_text(out_path / f"captions_short.{language}.vtt", vtt_text)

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


def _manim_quality_args(mode):
    if mode == "master":
        return ["-r", "3840,2160", "--fps", "60"]
    return ["-r", "1280,720", "--fps", "30"]


def compute_chapter_content_hash(
    chapter_num: int,
    mode: str = "preview",
    alignment_path: str | Path | None = None,
    repo_root: str | Path = REPO_ROOT,
) -> str:
    """Compute a deterministic SHA-256 content hash for a chapter build."""
    match = [c for c in CHAPTERS if c[0] == chapter_num]
    if not match:
        raise ValueError(f"Unknown chapter number: {chapter_num}")
    _, anim_fname, cls_name, _title = match[0]
    root = Path(repo_root)

    h = hashlib.sha256()
    h.update(f"chapter={chapter_num}|cls={cls_name}|mode={mode}\n".encode("utf-8"))

    dep_files = [
        root / anim_fname,
        *[root / sname for sname in CHAPTER_SHOT_DEPS.get(chapter_num, ())],
        root / "components" / "sync.py",
        root / "theme.py",
    ]
    if alignment_path is not None:
        dep_files.append(Path(alignment_path))

    for dep in dep_files:
        h.update(f"file={dep.name}\n".encode("utf-8"))
        if dep.is_file():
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

    content_hash = compute_chapter_content_hash(
        chapter_num, mode=mode, alignment_path=alignment_path, repo_root=root,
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

    cmd = [
        sys.executable, "-m", "manim", "render",
        *_manim_quality_args(mode),
        str(root / fname), cls_name,
    ]
    print(f"[build_video] running: {' '.join(cmd)}")
    try:
        subprocess.run(cmd, cwd=str(root), env=env, check=True, timeout=timeout)
        media_root = root / "media"
        matches = sorted(media_root.rglob(f"{cls_name}.mp4"), key=lambda p: p.stat().st_mtime, reverse=True)
        if not matches:
            raise FileNotFoundError(f"Rendered video not found for {cls_name}")
        rendered = matches[0]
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
    timeout=DEFAULT_FFMPEG_TIMEOUT,
    probe_timeout=DEFAULT_FFPROBE_TIMEOUT,
):
    """Concatenate chapter MP4s with direct image-to-image crossfades (no black gaps)."""
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    if len(video_paths) == 1:
        subprocess.run(
            ["ffmpeg", "-y", "-i", str(video_paths[0]), "-c", "copy", str(out_path)],
            check=True,
            timeout=timeout,
        )
        return out_path

    # Probe durations
    durs = []
    for vp in video_paths:
        res = subprocess.run(
            ["ffprobe", "-v", "error", "-show_entries", "format=duration",
             "-of", "default=noprint_wrappers=1:nokey=1", str(vp)],
            capture_output=True, text=True, check=True, timeout=probe_timeout,
        )
        durs.append(float(res.stdout.strip()))

    inputs = []
    for vp in video_paths:
        inputs.extend(["-i", str(vp)])

    filters = []
    cur_label = "[0:v]"
    offset = durs[0] - xfade_dur
    for i in range(1, len(video_paths)):
        next_label = f"[v{i}]" if i < len(video_paths) - 1 else "[vout]"
        filters.append(f"{cur_label}[{i}:v]xfade=transition=fade:duration={xfade_dur}:offset={max(0.0, offset):.3f}{next_label}")
        cur_label = next_label
        offset += durs[i] - xfade_dur

    cmd = [
        "ffmpeg", "-y", *inputs,
        "-filter_complex", ";".join(filters),
        "-map", "[vout]",
        "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "16",
        str(out_path),
    ]
    subprocess.run(cmd, check=True, timeout=timeout)
    return out_path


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
    for p in sorted(root.glob("shots*.py")):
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
            by_name[node.name] = (p.name, start_line, end_line)
        by_file[p.name] = classes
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

    # Untracked shots*.py files count as modified
    rc_untracked, out_untracked = _git_run(
        ["ls-files", "--others", "--exclude-standard", "--", "shots*.py"],
        repo_root=repo_root,
    )
    if rc_untracked == 0:
        for rel in out_untracked.splitlines():
            fname = rel.strip()
            if fname in by_file:
                _add([(fname, cls_name) for cls_name, _, _ in by_file[fname]])

    if base_ref:
        rc, diff_out = _git_run(
            ["diff", "--unified=0", base_ref, "--", "shots*.py"],
            repo_root=repo_root,
        )
        if rc == 0 and diff_out:
            _add(parse_git_diff_modified_shots(diff_out, by_file))
        return matched

    # 1. Working tree & staged changes vs HEAD
    rc, diff_wt = _git_run(["diff", "--unified=0", "HEAD", "--", "shots*.py"], repo_root=repo_root)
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
                    ["diff", "--unified=0", f"{mb_sha}..HEAD", "--", "shots*.py"],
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
        return [(fname, cls_name, f"smoke_{cls_name}.png") for fname, cls_name in mod_shots]

    return list(DEFAULT_SMOKE_TARGETS)


def render_shot(shot_name, mode="preview", timeout=DEFAULT_SHOT_RENDER_TIMEOUT):
    """Render a single shot Scene via Manim without rendering untouched shots."""
    by_name, _ = discover_shot_classes()
    if shot_name not in by_name:
        raise ValueError(f"Unknown shot class: {shot_name}")
    fname, _, _ = by_name[shot_name]
    cmd = [
        sys.executable, "-m", "manim", "render",
        *_manim_quality_args(mode),
        str(REPO_ROOT / fname), shot_name,
    ]
    print(f"[build_video] running: {' '.join(cmd)}")
    subprocess.run(cmd, cwd=str(REPO_ROOT), check=True, timeout=timeout)
    matches = sorted(MEDIA_DIR.rglob(f"{shot_name}.mp4"), key=lambda p: p.stat().st_mtime, reverse=True)
    if not matches:
        raise FileNotFoundError(f"Rendered video not found for {shot_name}")
    return matches[0]


def render_smoke_stills(
    out_dir=Path("/tmp"),
    shots=None,
    modified_only=True,
    base_ref=None,
    timeout=DEFAULT_SHOT_RENDER_TIMEOUT,
):
    """Render fast 720p smoke-test stills.

    By default (modified_only=True), renders ONLY shots modified in git diff and skips
    untouched shots. Pass explicit `shots` to render only specific shot class(es), or
    `modified_only=False` to render all DEFAULT_SMOKE_TARGETS.
    """
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    targets = resolve_smoke_targets(shots=shots, modified_only=modified_only, base_ref=base_ref)
    if not targets:
        print("[build_video] No modified shots detected; skipping untouched smoke renders.")
        return []

    produced = []
    for fname, cls_name, out_name in targets:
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
        produced.append(dest)
    return produced


# ---------------------------------------------------------------------------
# Native 9:16 Vertical Shorts & Delivery Packaging Wiring
# ---------------------------------------------------------------------------

def build_native_short_cmd(
    scene_name: str = DEFAULT_SHORT_SCENE,
    *,
    resolution: str = "1080,1920",
    fps: int = 30,
    repo_root: str | Path = REPO_ROOT,
) -> list[str]:
    """Build a Manim command to render directly from the native 9:16 `shorts/` package."""
    root = Path(repo_root)
    scene_file = root / "shorts" / "scene.py"
    return [
        sys.executable,
        "-m",
        "manim",
        "render",
        "-r",
        str(resolution),
        "--fps",
        str(int(fps)),
        str(scene_file),
        str(scene_name),
    ]


def render_native_short(
    scene_name: str = DEFAULT_SHORT_SCENE,
    *,
    out_path: str | Path | None = None,
    resolution: str = "1080,1920",
    fps: int = 30,
    timeout: float = DEFAULT_CHAPTER_RENDER_TIMEOUT,
    repo_root: str | Path = REPO_ROOT,
) -> Path:
    """Render a native 9:16 vertical Short directly from `shorts/scene.py` without `--video`."""
    root = Path(repo_root)
    scene_file = root / "shorts" / "scene.py"
    if not scene_file.is_file():
        raise FileNotFoundError(f"Native 9:16 Shorts scene file not found: {scene_file}")

    cmd = build_native_short_cmd(
        scene_name=scene_name,
        resolution=resolution,
        fps=fps,
        repo_root=root,
    )
    print(f"[build_video] running native 9:16 short: {' '.join(cmd)}")
    subprocess.run(cmd, cwd=str(root), check=True, timeout=timeout)

    media_root = root / "media"
    matches = sorted(media_root.rglob(f"{scene_name}.mp4"), key=lambda p: p.stat().st_mtime, reverse=True)
    if not matches:
        raise FileNotFoundError(f"Rendered native 9:16 Short not found for {scene_name}")
    rendered = matches[0]
    if out_path is not None:
        return _atomic_copy_file(rendered, out_path)
    return rendered


def build_localization_cmd(
    *,
    repo_root: str | Path = REPO_ROOT,
    export_en_captions: bool = True,
    validate_kit: bool = True,
    verify_vp9_video: str | Path | None = None,
) -> list[str]:
    """Construct the `scripts/localization_and_publish.py` invocation command."""
    root = Path(repo_root)
    script = root / "scripts" / "localization_and_publish.py"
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
    """Run `scripts/localization_and_publish.py` if present, enforcing explicit `timeout=`."""
    root = Path(repo_root)
    script = root / "scripts" / "localization_and_publish.py"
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


def discover_default_package_files(
    *,
    repo_root: str | Path = REPO_ROOT,
    extra_files: list[str | Path] | None = None,
) -> list[Path]:
    """Collect standard delivery artifacts (captions, metadata, thumbnails, manifests, optional video)."""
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
        "metadata_seo.md",
        "localization_manifest.json",
        "analytics_cadence.json",
        "engagement_kit.md",
    ):
        p = deliver / rel
        if p.is_file():
            candidates.append(p)
    thumbs_dir = deliver / "thumbnails"
    if thumbs_dir.is_dir():
        for png in sorted(thumbs_dir.glob("*.png")):
            if png.is_file() and png.name not in reserved_names and png not in candidates:
                candidates.append(png)
    for f in extra_files or ():
        fp = Path(f)
        if fp.is_file() and fp.name not in reserved_names and fp not in candidates:
            candidates.append(fp)
    return candidates


def run_delivery_packaging(
    out_dir: str | Path,
    files: list[str | Path] | None = None,
    *,
    qc_json: str | Path | None = None,
    meta: dict[str, str] | None = None,
    run_localization: bool = True,
    verify_vp9_video: str | Path | None = None,
    repo_root: str | Path = REPO_ROOT,
    timeout: float = DEFAULT_PACKAGE_TIMEOUT,
) -> Path:
    """Wire localization/publish verification (if present) + `package_delivery.py` bundling."""
    root = Path(repo_root)
    if run_localization:
        run_localization_and_publish(
            repo_root=root,
            export_en_captions=True,
            validate_kit=True,
            verify_vp9_video=verify_vp9_video,
            timeout=timeout,
        )
    package_files = (
        [Path(f) for f in files]
        if files
        else discover_default_package_files(
            repo_root=root,
            extra_files=[verify_vp9_video] if verify_vp9_video else None,
        )
    )
    if not package_files:
        raise ValueError("No deliverable files found to package")
    return audio_master.package_release(
        out_dir=out_dir,
        files=package_files,
        qc_json=qc_json,
        meta=meta,
        timeout=timeout,
    )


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
    parser.add_argument("--sfx-timeline", action="store_true", help="Generate default chapter-transition SFX timeline JSON.")
    parser.add_argument("--finalize", action="store_true", help="Loudness-normalize & mux voiceover + SFX onto rendered video.")
    parser.add_argument("--video", help="Input video for --finalize, --localize/--package VP9 check, or legacy --short fallback.")
    parser.add_argument("--voice", help="Input Iraqi voiceover WAV/M4A for --finalize.")
    parser.add_argument("--music", help="Optional music bed for --finalize (auto-ducked under voice).")
    parser.add_argument("--timeline", help="Optional SFX timeline JSON for --finalize.")
    parser.add_argument("--standard", choices=["youtube", "short", "ebu", "atsc"], default="youtube", help="Loudness target.")
    parser.add_argument("--codec", choices=["h264", "prores"], default="h264", help="Master codec (h264 delivery or prores archive).")
    parser.add_argument("--out", help="Output path for --finalize, --short, or --package.")
    parser.add_argument("--short", action="store_true", help="Render native 9:16 vertical Short from shorts/ (or legacy crop fallback if --video is given).")
    parser.add_argument("--short-4k", action="store_true", help="Render native 9:16 vertical Short at 2160x3840 @ 60fps.")
    parser.add_argument("--short-scene", default=DEFAULT_SHORT_SCENE, help="Native 9:16 Shorts scene class in shorts/scene.py.")
    parser.add_argument("--localize", action="store_true", help="Run scripts/localization_and_publish.py (EN captions, kit validation, optional VP9 check).")
    parser.add_argument("--package", action="store_true", help="Bundle final deliverables with SHA-256 checksums via package_delivery.py.")
    parser.add_argument("--package-files", nargs="+", help="Explicit file list to bundle with --package.")
    parser.add_argument("--qc-json", help="Optional qc.json path to embed in --package manifest.")
    parser.add_argument("--smoke", action="store_true", help="Render smoke-test PNG stills to /tmp (modified shots only by default).")
    parser.add_argument("--shots", action="append", help="Render ONLY specified shot class(es) (comma-separated or repeated).")
    parser.add_argument("--modified-only", action="store_true", help="Render ONLY shots modified in git diff (default for --smoke; also filters --preview).")
    parser.add_argument("--all-smoke", action="store_true", help="Render all default smoke stills even if unmodified.")
    parser.add_argument("--base-ref", help="Optional git ref (e.g. HEAD, origin/main, HEAD~1) for modified-shot detection.")
    parser.add_argument("--preview", action="store_true", help="Render 720p30 preview video.")
    parser.add_argument("--master", action="store_true", help="Render 4K60 master video.")
    parser.add_argument("--chapter", type=int, help="Render only this chapter number (1..14).")
    parser.add_argument("--workers", type=int, default=1, help="Parallel worker count for chapter builds (default: 1).")
    parser.add_argument("--resume", action="store_true", help="Skip already-rendered chapters whose content hash matches.")
    args = parser.parse_args(argv)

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
        srt, vtt, n_cues, problems = generate_short_captions(scene_name=args.short_scene)
        print(
            f"[build_video] short captions ({args.short_scene}): {n_cues} cues -> "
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
        default_events = [{"t": float(i * 60), "preset": "transition"} for i in range(1, len(CHAPTERS))]
        payload, out_tl = audio_master.build_sfx_timeline(default_events)
        print(f"[build_video] sfx timeline: {len(payload['sounds'])} cues -> {out_tl}")

    if args.smoke:
        paths = render_smoke_stills(
            shots=args.shots,
            modified_only=not args.all_smoke,
            base_ref=args.base_ref,
        )
        if paths:
            print(f"[build_video] smoke stills: {', '.join(str(p) for p in paths)}")

    if args.preview or args.master:
        mode = "master" if args.master else "preview"
        explicit_shots = parse_shot_list(args.shots)
        if explicit_shots:
            vids = [render_shot(s, mode=mode) for s in explicit_shots]
            print(f"[build_video] rendered shots ({mode}): {', '.join(str(v) for v in vids)}")
        elif args.modified_only:
            mod_shots = detect_modified_shots(base_ref=args.base_ref)
            if not mod_shots:
                print(f"[build_video] No modified shots detected; skipping untouched {mode} renders.")
            else:
                vids = [render_shot(cls_name, mode=mode) for _, cls_name in mod_shots]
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
            out = DELIVER_DIR / f"ministry_digital_economy_{mode}.mp4"
            concat_chapters_crossfade(vids, out)
            print(f"[build_video] assembled 14 chapters ({mode}): {out}")

    if args.finalize:
        if not args.video or not args.voice or not args.out:
            parser.error("--finalize requires --video, --voice, and --out")
        out = audio_master.finalize_master(
            args.video, args.voice, args.out,
            timeline_path=args.timeline, music_path=args.music,
            standard=args.standard, codec=args.codec,
        )
        print(f"[build_video] finalized ({args.standard}/{args.codec}): {out}")

    if args.short or args.short_4k:
        is_4k = bool(args.short_4k or args.master)
        if args.video:
            # Optional legacy crop/master fallback from an existing rendered video
            w, h = (2160, 3840) if is_4k else (1080, 1920)
            out = args.out or str(DELIVER_DIR / f"ministry_digital_economy_short_{w}x{h}.mp4")
            srt_short = DELIVER_DIR / "captions_short.ar.srt"
            out_path = audio_master.render_vertical_short(
                args.video,
                out,
                subtitles_srt=srt_short if srt_short.exists() else None,
                width=w,
                height=h,
            )
            print(f"[build_video] vertical short legacy fallback ({w}x{h}): {out_path}")
        else:
            # Default: render directly from the native 9:16 `shorts/` vertical package
            res_str = "2160,3840" if is_4k else "1080,1920"
            fps_val = 60 if is_4k else 30
            out_path = render_native_short(
                scene_name=args.short_scene,
                out_path=args.out,
                resolution=res_str,
                fps=fps_val,
            )
            print(f"[build_video] native 9:16 vertical short ({res_str} @ {fps_val}fps): {out_path}")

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
            qc_json=args.qc_json,
            run_localization=not args.localize,
            verify_vp9_video=args.video,
        )
        print(f"[build_video] packaged deliverables -> {packaged}")


if __name__ == "__main__":
    main()
