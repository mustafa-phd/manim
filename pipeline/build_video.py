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
  python3 pipeline/build_video.py --export-clips                 # Render all chapter shots at HD 1280x720 -> videos/<ep>/clips/
  python3 pipeline/build_video.py --preview --modified-only      # 720p30 preview for modified shots only
  python3 pipeline/build_video.py --draft --workers 4 --resume   # Fast 480p15 draft preview
  python3 pipeline/build_video.py --preview --workers 4 --resume # Parallel resumable 720p30 14-chapter build
  python3 pipeline/build_video.py --master --workers 4 --resume  # Parallel resumable 4K60 14-chapter master
  python3 pipeline/build_video.py --chapter 1 --preview          # Single chapter render
  python3 pipeline/build_video.py --dubbing-stems --voice v.wav --out videos/iraq-digital-govt/dubbing_stems
  python3 pipeline/build_video.py --package                      # Full release bundle with chapters, metadata & sources
"""
from __future__ import annotations

import argparse
import ast
import concurrent.futures
import hashlib
import importlib
import inspect
import io
import json
import logging
import os
import posixpath
import re
import shutil
import site
import subprocess
import sys
import tempfile
import threading
import time
from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

if __package__ in (None, ""):
    site.addsitedir(str(Path(__file__).resolve().parent.parent))

from components.cues import (
    align_chapters_word_cues,
    compute_chapter_crossfade_schedule,
    summarize_alignment_matches,
)
from components.plates import atomic_save_image
from pipeline.common import (
    DEFAULT_PACKAGE_TIMEOUT,
    PNG_CICP_SRGB_PAYLOAD,
    atomic_copy_file,
    atomic_write_bytes,
    atomic_write_text,
    safe_ffmpeg_io_path,
    bootstrap_cli_package as _bootstrap_cli_package,
    inject_png_cicp_bytes,
    parse_ast_cached,
    read_png_cicp,
    run_subprocess,
    safe_open_image,
)

_bootstrap_cli_package(__package__, __file__)

from pipeline.episode import (
    BUILD_DIR,
    DEFAULT_DUBBING_STEMS_DIR as DEFAULT_DUBBING_STEMS_DIR,
    DEFAULT_EPISODE_SLUG,
    DEFAULT_FFMPEG_TIMEOUT,
    DEFAULT_FFPROBE_TIMEOUT,
    DELIVER_DIR,
    DIST_DIR as DIST_DIR,
    EPISODE_DIR as EPISODE_DIR,
    REPO_ROOT,
    SCRIPT_PATH,
    episode_slug as _episode_slug,
    is_default_episode as _is_default_episode,
    load_episode_plugin,
    resolve_episode_build_dir,
    resolve_episode_clips_dir,
    resolve_episode_dir,
    resolve_episode_dist_dir,
    resolve_episode_script_path,
)
from pipeline.qc_core import VALID_C2PA_POLICIES
from pipeline.shot_discovery import (
    discover_shot_classes,
)

EPISODE_REL = f"videos/{DEFAULT_EPISODE_SLUG}"


def _episode_build_dir(
    episode: str | Path | None = None,
    *,
    repo_root: str | Path = REPO_ROOT,
) -> Path:
    """Return the episode-scoped build directory (`build/` for default, `build/<slug>/` otherwise)."""
    root = Path(repo_root)
    if root != REPO_ROOT:
        return resolve_episode_build_dir(episode, repo_root=root)
    if _is_default_episode(episode, repo_root=root):
        return BUILD_DIR
    return BUILD_DIR / _episode_slug(episode, repo_root=root)


def _episode_dist_dir(
    episode: str | Path | None = None,
    *,
    repo_root: str | Path = REPO_ROOT,
) -> Path:
    """Return the canonical episode delivery directory (`videos/<slug>/` directly)."""
    root = Path(repo_root)
    if root == REPO_ROOT and _is_default_episode(episode, repo_root=root):
        return DELIVER_DIR
    return resolve_episode_dist_dir(episode, repo_root=root)


def _episode_state_path(
    episode: str | Path | None = None,
    *,
    repo_root: str | Path = REPO_ROOT,
) -> Path:
    """Return the episode-scoped chapter build state JSON path."""
    return _episode_build_dir(episode, repo_root=repo_root) / "chapter_build_state.json"


def _episode_output_stem(
    episode: str | Path | None = None,
    *,
    repo_root: str | Path = REPO_ROOT,
) -> str:
    """Return the output filename stem for an episode."""
    if _is_default_episode(episode, repo_root=repo_root):
        return "ministry_digital_economy"
    return _episode_slug(episode, repo_root=repo_root)


def _bv_is_default_ep_dir(ep_dir: Path, root: Path) -> bool:
    default_ep = (root / "videos" / DEFAULT_EPISODE_SLUG).resolve()
    try:
        return ep_dir.resolve() == default_ep
    except OSError:
        return ep_dir.name == DEFAULT_EPISODE_SLUG


def discover_episode_script(
    episode_dir: str | Path | None = None,
    *,
    repo_root: str | Path = REPO_ROOT,
) -> Path:
    """Locate the canonical script file for an episode directory without cross-episode fallback."""
    root = Path(repo_root)
    ep_dir = Path(episode_dir) if episode_dir is not None else resolve_episode_dir(repo_root=root)
    is_default = _bv_is_default_ep_dir(ep_dir, root)

    try:
        preferred = ep_dir / resolve_episode_script_path(ep_dir.name, repo_root=root).name
    except ValueError:
        preferred = ep_dir / "script.txt"
    if preferred.is_file():
        return preferred
    for search_dir in (ep_dir, ep_dir / "data"):
        if not search_dir.is_dir():
            continue
        for pattern in ("script*.txt", "narration*.txt"):
            matches = sorted(search_dir.glob(pattern))
            if matches:
                return matches[0]
    return preferred if is_default else (ep_dir / "script.txt")


def discover_episode_chapters(
    episode_dir: str | Path | None = None,
    *,
    repo_root: str | Path = REPO_ROOT,
) -> list[tuple[int, str, str, str]]:
    """Return ordered `(chapter_num, rel_anim_path, scene_class, title)` tuples for an episode."""
    root = Path(repo_root)
    ep_dir = Path(episode_dir) if episode_dir is not None else resolve_episode_dir(repo_root=root)
    if _bv_is_default_ep_dir(ep_dir, root):
        return list(CHAPTERS)

    chapters_dir = ep_dir / "chapters" if (ep_dir / "chapters").is_dir() else ep_dir
    if not chapters_dir.is_dir():
        return []
    discovered: list[tuple[int, str, str, str]] = []
    drivers_path = chapters_dir / "drivers.py"
    if drivers_path.is_file():
        try:
            rel_path = drivers_path.relative_to(root).as_posix()
        except ValueError:
            rel_path = str(drivers_path)
        try:
            tree = parse_ast_cached(drivers_path, filename=str(drivers_path))
            for node in tree.body:
                if isinstance(node, ast.ClassDef) and node.name.startswith("Chapter") and node.name != "ChapterDriver":
                    m = re.search(r"(\d+)", node.name)
                    ch_num = int(m.group(1)) if m else len(discovered) + 1
                    discovered.append((ch_num, rel_path, node.name, node.name))
        except (OSError, SyntaxError):
            pass
        if discovered:
            return sorted(discovered, key=lambda x: x[0])

    for idx, anim_path in enumerate(sorted(chapters_dir.glob("anim*.py")), start=1):
        if anim_path.name == "anim_base.py":
            continue
        try:
            rel_path = anim_path.relative_to(root).as_posix()
        except ValueError:
            rel_path = str(anim_path)
        cls_name = f"Chapter{idx:02d}"
        try:
            tree = parse_ast_cached(anim_path, filename=str(anim_path))
            for node in tree.body:
                if isinstance(node, ast.ClassDef):
                    bases = [ast.unparse(b) for b in node.bases]
                    if any("Scene" in b or "Chapter" in b for b in bases) or node.name.startswith("Chapter"):
                        cls_name = node.name
                        break
        except (OSError, SyntaxError):
            pass
        m = re.search(r"(\d+)", anim_path.stem)
        ch_num = int(m.group(1)) if m else idx
        discovered.append((ch_num, rel_path, cls_name, anim_path.stem))
    return discovered


def discover_chapter_shot_deps(
    chapter_num: int,
    *,
    episode: str | Path | None = None,
    repo_root: str | Path = REPO_ROOT,
) -> tuple[str, ...]:
    """Return shot module relative paths owned by `chapter_num` for the selected episode."""
    root = Path(repo_root)
    if _is_default_episode(episode, repo_root=root):
        return tuple(CHAPTER_SHOT_DEPS.get(chapter_num, ()))
    ep_dir = resolve_episode_dir(episode, repo_root=root)
    chapters_dir = ep_dir / "chapters" if (ep_dir / "chapters").is_dir() else ep_dir
    if not chapters_dir.is_dir():
        return ()
    deps: list[str] = []
    for cand in sorted(chapters_dir.glob(f"shots{chapter_num:02d}*.py")):
        try:
            deps.append(cand.relative_to(root).as_posix())
        except ValueError:
            deps.append(str(cand))
    return tuple(deps)


def resolve_watch_targets(
    *,
    repo_root: str | Path = REPO_ROOT,
    episode: str | Path | None = None,
    chapter: int | None = None,
    explicit_shots: Sequence[str] | None = None,
) -> list[Path]:
    """Build the deduplicated list of watch targets (chapter drivers + shot modules + shared modules)
    for `--watch` hot re-render."""
    root = Path(repo_root)
    ep_dir = resolve_episode_dir(episode, repo_root=root)
    ep_chapters = ep_dir / "chapters" if (ep_dir / "chapters").is_dir() else ep_dir
    is_default = _is_default_episode(episode, repo_root=root)

    targets: list[Path] = [root / "components" / "tokens.py", root / "components" / "arabic.py", root / "components"]
    ep_config = ep_dir / "episode_config.py"
    if ep_config.is_file():
        targets.append(ep_config)
    if chapter is not None:
        ep_ch_list = discover_episode_chapters(ep_dir, repo_root=root)
        match = [c for c in ep_ch_list if c[0] == chapter]
        if match:
            targets.append(root / match[0][1])
        for sname in discover_chapter_shot_deps(chapter, episode=episode, repo_root=root):
            targets.append(root / sname)
    elif explicit_shots:
        by_name, _ = discover_shot_classes(repo_root=root, episode=episode)
        for s in explicit_shots:
            if s in by_name:
                targets.append(root / by_name[s][0])
    else:
        anim_files = sorted(ep_chapters.glob("anim*.py")) if ep_chapters.is_dir() else []
        drivers_file = ep_chapters / "drivers.py"
        if drivers_file.is_file():
            anim_files.append(drivers_file)
        shot_files = sorted(ep_chapters.glob("shots*.py")) if ep_chapters.is_dir() else []
        targets.extend(anim_files)
        targets.extend(shot_files)
        if is_default and not shot_files:
            targets.extend(sorted(root.glob("shots*.py")))

    seen: set[Path] = set()
    unique: list[Path] = []
    for t in targets:
        if t not in seen:
            seen.add(t)
            unique.append(t)
    return unique


def resolve_incremental_watch_targets(
    changed_files: Sequence[str | Path],
    *,
    repo_root: str | Path = REPO_ROOT,
    episode: str | Path | None = None,
    chapter: int | None = None,
    explicit_shots: Sequence[str] | None = None,
) -> dict[str, Any]:
    """Map changed watch files to the minimal incremental rebuild targets (changed chapters or shots)."""
    root = Path(repo_root).resolve()
    ep_dir = resolve_episode_dir(episode, repo_root=root)
    ep_chapters = discover_episode_chapters(ep_dir, repo_root=root)

    if explicit_shots:
        return {"scope": "shots", "shots": list(explicit_shots), "chapters": []}
    if chapter is not None:
        return {"scope": "chapters", "shots": [], "chapters": [int(chapter)]}

    anim_to_ch: dict[Path, list[int]] = {}
    for ch_num, rel_anim, _cls_name, _title in ep_chapters:
        p = Path(rel_anim)
        anim_to_ch.setdefault((p if p.is_absolute() else (root / p)).resolve(), []).append(ch_num)

    _, by_file = discover_shot_classes(repo_root=root, episode=episode)
    shot_file_to_classes: dict[Path, list[str]] = {}
    for rel_fname, entries in by_file.items():
        p = Path(rel_fname)
        shot_file_to_classes[(p if p.is_absolute() else (root / p)).resolve()] = [
            cls_name for cls_name, _, _ in entries
        ]

    changed_chapters: list[int] = []
    changed_shots: list[str] = []
    needs_full = False

    for raw in changed_files:
        cp = Path(raw).resolve()
        if cp in anim_to_ch:
            for ch_num in anim_to_ch[cp]:
                if ch_num not in changed_chapters:
                    changed_chapters.append(ch_num)
        elif cp in shot_file_to_classes:
            for cls_name in shot_file_to_classes[cp]:
                if cls_name not in changed_shots:
                    changed_shots.append(cls_name)
        else:
            needs_full = True

    if needs_full or (not changed_chapters and not changed_shots):
        return {"scope": "full", "shots": [], "chapters": [num for num, *_ in ep_chapters]}
    if changed_chapters and not changed_shots:
        return {"scope": "chapters", "shots": [], "chapters": sorted(changed_chapters)}
    if changed_shots and not changed_chapters:
        return {"scope": "shots", "shots": changed_shots, "chapters": []}
    return {"scope": "mixed", "shots": changed_shots, "chapters": sorted(changed_chapters)}


DEFAULT_STATE_PATH = BUILD_DIR / "chapter_build_state.json"

CANONICAL_FONT = "Noto Kufi Arabic"
MIN_PYTHON = (3, 11)
ALIGNMENT_ENV_VAR = "MANIM_ALIGNMENT_JSON"

# Canonical HD (1280x720) target for repo-stored preview/shot PNGs (`videos/<episode>/clips/`):
# fast, lightweight, sharp mobile inspection without bloating the repo.
PREVIEW_PNG_WIDTH = 1280
PREVIEW_PNG_HEIGHT = 720
PREVIEW_PNG_RESOLUTION = f"{PREVIEW_PNG_WIDTH}x{PREVIEW_PNG_HEIGHT}"
PREVIEW_PNG_MANIM_RES = f"{PREVIEW_PNG_WIDTH},{PREVIEW_PNG_HEIGHT}"

# Explicit timeout constants (seconds) — 100% of subprocess calls enforce timeout=
DEFAULT_GIT_TIMEOUT = 30
DEFAULT_PREFLIGHT_TIMEOUT = 15
# Timeouts re-exported from pipeline.episode (DEFAULT_FFPROBE_TIMEOUT, DEFAULT_FFMPEG_TIMEOUT)
DEFAULT_SHOT_RENDER_TIMEOUT = 300
DEFAULT_CHAPTER_RENDER_TIMEOUT = 900

def _load_default_episode_tables() -> tuple[
    list[tuple[str, str, str]], list[tuple[int, str, str, str]], dict[int, tuple[str, ...]],
]:
    """Load default smoke targets, chapter drivers, and shot deps from ``episode.json``."""
    plugin = load_episode_plugin(DEFAULT_EPISODE_SLUG, repo_root=REPO_ROOT, required=False)
    if plugin is None:
        return [], [], {}
    return (plugin.smoke_target_tuples(EPISODE_REL), plugin.chapter_tuples(EPISODE_REL), plugin.chapter_shot_deps_map(EPISODE_REL),)


DEFAULT_SMOKE_TARGETS, CHAPTERS, CHAPTER_SHOT_DEPS = _load_default_episode_tables()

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


def _bv_validate_workers(workers: int) -> None:
    if workers < 1:
        raise ValueError(f"workers must be >= 1, got {workers}")


def _bv_preflight_entry(
    name: str,
    ok: bool,
    detail: str,
    fix: str = "",
    **extra: Any,
) -> dict[str, Any]:
    entry: dict[str, Any] = {"name": name, "required": True, "ok": ok, "detail": detail, "fix": "" if ok else fix}
    if extra:
        entry.update(extra)
    return entry


def _bv_resolve_episode_chapters(
    episode: str | Path | None,
    repo_root: str | Path = REPO_ROOT,
) -> tuple[Path, Path, str, list[tuple[int, str, str, str]]]:
    root = Path(repo_root)
    ep_dir = resolve_episode_dir(episode, repo_root=root)
    return root, ep_dir, _episode_slug(episode, repo_root=root), discover_episode_chapters(ep_dir, repo_root=root)


def _bv_is_resume_hit(rec: Any, content_hash: str, *, lossless: bool = True) -> bool:
    expected_suffix = ".mov" if lossless else ".mp4"
    output = rec.get("output") if isinstance(rec, dict) else None
    return (
        isinstance(rec, dict)
        and rec.get("status") == "ok"
        and rec.get("hash") == content_hash
        and isinstance(output, (str, Path))
        and Path(output).suffix.lower() == expected_suffix
        and is_chapter_output_valid(output)
    )


def _bv_manim_cmd(
    mode: str,
    src_path: str | Path,
    *scene_names: str,
    lossless: bool = False,
    save_sections: bool = False,
    media_dir: str | Path | None = None,
) -> list[str]:
    cmd = [sys.executable, "-m", "manim", "render", *_manim_quality_args(mode)]
    if lossless:
        cmd.extend(["--format", "mov"])
    if save_sections:
        cmd.append("--save_sections")
    if media_dir is not None:
        cmd.extend(["--media_dir", str(media_dir)])
    cmd.extend([str(src_path), *scene_names])
    return cmd


def _bv_manim_still_cmd(
    src_path: str | Path,
    *scene_names: str,
    resolution: str | None = PREVIEW_PNG_MANIM_RES,
    media_dir: str | Path | None = None,
    low_quality: bool = False,
) -> list[str]:
    cmd = [sys.executable, "-m", "manim", "render", "-s", "--disable_caching"]
    if low_quality:
        cmd.append("-ql")
    else:
        cmd.extend(["-r", str(resolution), "--format", "png"])
    if media_dir is not None:
        cmd.extend(["--media_dir", str(media_dir)])
    cmd.extend([str(src_path), *scene_names])
    return cmd


def _bv_latest_png(media_dir: Path, cls_name: str, error_msg: str) -> Path:
    imgs = sorted(media_dir.rglob(f"{cls_name}*.png"), key=lambda p: p.stat().st_mtime, reverse=True)
    if not imgs:
        raise FileNotFoundError(error_msg)
    return imgs[0]


def _bv_write_cicp_png_copy(src: Path, dest: Path) -> Path:
    if read_png_cicp(src) == PNG_CICP_SRGB_PAYLOAD:
        return atomic_copy_file(src, dest)
    return atomic_write_bytes(dest, inject_png_cicp_bytes(src.read_bytes(), PNG_CICP_SRGB_PAYLOAD))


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
    _bv_validate_workers(workers)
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

# ---------------------------------------------------------------------------
# Environment & Asset Preflight Gate
# ---------------------------------------------------------------------------

def _default_import(name: str) -> Any:
    mod = importlib.import_module(name)
    if name == "manim" and getattr(mod, "__file__", None) is None and not hasattr(mod, "Scene"):
        raise ImportError("manim package is not installed (only a namespace directory was found)")
    return mod


def _default_preflight_run(cmd: list[str]) -> subprocess.CompletedProcess[str]:
    return run_subprocess(cmd, check=False, timeout=DEFAULT_PREFLIGHT_TIMEOUT)


def _preflight_check_font(
    which_fn: Callable[[str], str | None],
    run_fn: Callable[[list[str]], Any],
) -> dict[str, Any]:
    """Verify strict Noto Kufi Arabic (Regular + Bold) availability via fontconfig."""
    font_fix = "sudo apt-get install -y fonts-noto-core && fc-cache -fv"
    if not which_fn("fc-list"):
        return _bv_preflight_entry(
            "font:Noto Kufi Arabic", False,
            "fc-list not found on PATH; cannot verify Noto Kufi Arabic",
            "sudo apt-get install -y fontconfig fonts-noto-core && fc-cache -fv",
        )
    proc = run_fn(["fc-list", "--", ":", "family", "style"])
    stdout = getattr(proc, "stdout", "") or ""
    matching = [ln for ln in stdout.splitlines() if CANONICAL_FONT.lower() in ln.lower()]
    if not matching:
        return _bv_preflight_entry("font:Noto Kufi Arabic", False, f"{CANONICAL_FONT!r} not found in fontconfig", font_fix)
    if not any(re.search(r"style=.*\bBold\b", ln) for ln in matching):
        return _bv_preflight_entry("font:Noto Kufi Arabic", False, f"{CANONICAL_FONT!r} installed, but Bold weight is missing", font_fix)
    return _bv_preflight_entry("font:Noto Kufi Arabic", True, f"{CANONICAL_FONT} installed with Bold weight ({len(matching)} faces)")


def _preflight_check_manifest_and_assets(ep_dir: Path, root: Path) -> list[dict[str, Any]]:
    """Verify `assets/media_manifest.json` integrity and presence of referenced 4K photo assets."""
    ep_manifest = ep_dir / "assets" / "media_manifest.json"
    manifest_file = ep_manifest if ep_manifest.is_file() else (root / "assets" / "media_manifest.json")
    manifest_data: list[dict[str, Any]] | None = None
    out: list[dict[str, Any]] = []
    if not manifest_file.is_file():
        out.append(_bv_preflight_entry(
            "manifest:assets", False, f"Missing asset manifest: {manifest_file}",
            "Run `python3 pipeline/media_selector.py --resolve --offline --write-manifest`",
        ))
    else:
        try:
            parsed_manifest = json.loads(manifest_file.read_text(encoding="utf-8"))
            if not isinstance(parsed_manifest, list) or not parsed_manifest:
                raise ValueError("manifest must be a non-empty JSON array")
            bad_entries = [i for i, e in enumerate(parsed_manifest) if not isinstance(e, dict) or not e.get("path")]
            if bad_entries:
                raise ValueError(f"{len(bad_entries)} manifest entries missing 'path'")
            manifest_data = parsed_manifest
            out.append(_bv_preflight_entry("manifest:assets", True, f"assets/media_manifest.json valid ({len(manifest_data)} entries)"))
        except Exception as exc:
            out.append(_bv_preflight_entry(
                "manifest:assets", False, f"Malformed asset manifest: {exc}",
                "Regenerate via `python3 pipeline/media_selector.py --resolve --offline --write-manifest`",
            ))

    if manifest_data is None:
        out.append(_bv_preflight_entry(
            "assets:4k_photos", False,
            "Cannot verify 4K photographic assets (asset manifest missing or malformed)",
            "Run `python3 pipeline/media_selector.py --resolve --write-manifest`",
        ))
        return out

    real_dir = manifest_file.parent / "real"
    real_root_resolved = real_dir.resolve()
    missing_assets: list[str] = []
    present_assets = 0
    for entry in manifest_data:
        rel_asset = str(entry.get("path", "")).strip()
        if not rel_asset or "\x00" in rel_asset:
            missing_assets.append(rel_asset or "<empty>")
            continue
        cand_path = (real_dir / rel_asset).resolve()
        try:
            cand_path.relative_to(real_root_resolved)
        except ValueError:
            missing_assets.append(rel_asset)
            continue
        if cand_path.is_file() and cand_path.stat().st_size > 0:
            present_assets += 1
        else:
            missing_assets.append(rel_asset)
    if missing_assets:
        sample = ", ".join(missing_assets[:5])
        suffix = f" (+{len(missing_assets) - 5} more)" if len(missing_assets) > 5 else ""
        out.append(_bv_preflight_entry(
            "assets:4k_photos", False,
            f"Missing {len(missing_assets)}/{len(manifest_data)} required 4K photographic asset(s) under {real_dir.name}/: {sample}{suffix}",
            "Run `python3 pipeline/media_selector.py --resolve --write-manifest` to fetch missing 4K photographic assets",
            missing_count=len(missing_assets),
            missing_sample=missing_assets[:10],
        ))
    else:
        out.append(_bv_preflight_entry(
            "assets:4k_photos", True,
            f"All {present_assets} required 4K photographic assets present under assets/real/",
        ))
    return out


def run_preflight(
    *,
    repo_root: str | Path = REPO_ROOT,
    episode: str | Path | None = None,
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
    py_ok = vinfo[:2] >= MIN_PYTHON
    checks: list[dict[str, Any]] = [_bv_preflight_entry(
        "python_version", py_ok, f"Python {py_ver} (minimum {MIN_PYTHON[0]}.{MIN_PYTHON[1]})",
        f"Install Python {MIN_PYTHON[0]}.{MIN_PYTHON[1]}+ and recreate your environment",
    )]

    try:
        manim_mod = import_fn("manim")
        checks.append(_bv_preflight_entry("package:manim", True, f"manim ({getattr(manim_mod, '__version__', 'installed')})"))
    except Exception as exc:
        checks.append(_bv_preflight_entry("package:manim", False, f"missing ({exc})", 'pip install "manim>=0.22.0,<0.23.0"'))

    for binary in ("ffmpeg", "ffprobe"):
        found = which_fn(binary)
        checks.append(_bv_preflight_entry(
            f"binary:{binary}", bool(found), found if found else f"{binary} not found on PATH", "sudo apt-get install -y ffmpeg",
        ))

    checks.append(_preflight_check_font(which_fn, run_fn))

    try:
        theme_mod = import_fn("components.tokens")
        pairs = theme_mod.validate_all_wcag_pairs()
        apca_pairs = theme_mod.validate_all_apca_pairs()
        checks.append(_bv_preflight_entry(
            "theme:wcag_palette", True,
            f"WCAG 2.2 AA/AAA + WCAG 3.0 APCA gate passed ({len(pairs)} WCAG pairs, {len(apca_pairs)} APCA pairs verified)",
        ))
    except Exception as exc:
        checks.append(_bv_preflight_entry(
            "theme:wcag_palette", False, str(exc),
            "Run `python3 -c 'from components.tokens import validate_all_wcag_pairs, validate_all_apca_pairs; validate_all_wcag_pairs(); validate_all_apca_pairs()'` and fix failing WCAG 2.2 / WCAG 3.0 APCA contrast tokens",
        ))

    ep_dir = resolve_episode_dir(episode, repo_root=root)
    script_file = discover_episode_script(ep_dir, repo_root=root)
    if script_file.is_file() and script_file.stat().st_size > 0:
        line_count = len([ln for ln in script_file.read_text(encoding="utf-8").splitlines() if ln.strip()])
        try:
            script_rel = str(script_file.relative_to(root))
        except ValueError:
            script_rel = str(script_file)
        checks.append(_bv_preflight_entry("script:canonical", True, f"{script_rel} ({line_count} non-empty paragraphs)"))
    else:
        checks.append(_bv_preflight_entry(
            "script:canonical", False, f"Missing or empty canonical script: {script_file}", f"Restore {script_file} before building",
        ))

    checks.extend(_preflight_check_manifest_and_assets(ep_dir, root))

    logo_file = root / "assets" / "brand" / "logo_nobg.png"
    logo_ok = logo_file.is_file() and logo_file.stat().st_size > 0
    checks.append(_bv_preflight_entry(
        "brand:logo", logo_ok,
        "assets/brand/logo_nobg.png present" if logo_ok else f"Missing persistent logo: {logo_file}",
        "Restore assets/brand/logo_nobg.png",
    ))

    required_failures = [c for c in checks if c["required"] and not c["ok"]]
    return {
        "status": "PASS" if not required_failures else "FAIL",
        "python": py_ver,
        "summary": {"total": len(checks), "passed": sum(1 for c in checks if c["ok"]), "required_failures": len(required_failures)},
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


def ensure_preflight(
    repo_root: str | Path = REPO_ROOT,
    *,
    episode: str | Path | None = None,
) -> dict[str, Any]:
    """Run environment preflight and raise `PreflightError` if any required check fails."""
    report = run_preflight(repo_root=repo_root, episode=episode)
    if report["status"] != "PASS":
        raise PreflightError(report)
    return report


# ---------------------------------------------------------------------------
# Audio Alignment Handoff (audio_master -> build_video -> components.sync)
# ---------------------------------------------------------------------------

def _extract_chapter_word_cues(
    anim_path: Path,
    ch_num: int | None = None,
    class_name: str | None = None,
) -> list[Any]:
    """Extract chapter word cues (`CH{ch_num:02d}_WORD_CUES` or `WORD_CUES`) from a chapter driver
    file without importing Manim.

    Uses `ast.parse` + `ast.literal_eval` so headless alignment (`--align`) works cleanly
    even in sandboxes where Manim is not installed.
    """
    if not anim_path.is_file():
        return []
    try:
        tree = parse_ast_cached(anim_path, filename=str(anim_path))
    except (OSError, SyntaxError):
        return []

    resolved_ch_num = ch_num
    if resolved_ch_num is None and class_name:
        m_cls = re.search(r"(\d+)", str(class_name))
        if m_cls:
            resolved_ch_num = int(m_cls.group(1))
    if resolved_ch_num is None:
        m_stem = re.search(r"(\d+)", anim_path.stem)
        if m_stem:
            resolved_ch_num = int(m_stem.group(1))

    candidate_names: list[str] = []
    if resolved_ch_num is not None:
        candidate_names.append(f"CH{int(resolved_ch_num):02d}_WORD_CUES")
    candidate_names.append("WORD_CUES")

    assignments: dict[str, ast.AST] = {}
    for node in tree.body:
        if isinstance(node, ast.Assign):
            for tgt in node.targets:
                if isinstance(tgt, ast.Name) and tgt.id in candidate_names:
                    assignments[tgt.id] = node.value
        elif isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name):
            if node.target.id in candidate_names and node.value is not None:
                assignments[node.target.id] = node.value

    for name in candidate_names:
        value_node = assignments.get(name)
        if value_node is not None:
            try:
                val = ast.literal_eval(value_node)
                return list(val) if isinstance(val, (list, tuple)) else []
            except (ValueError, SyntaxError):
                continue

    try:
        mod = importlib.import_module(f"chapters.{anim_path.stem}")
        mod_file = getattr(mod, "__file__", None)
        if mod_file and Path(mod_file).resolve() == anim_path.resolve():
            for name in candidate_names:
                val = getattr(mod, name, None)
                if isinstance(val, (list, tuple)):
                    return list(val)
    except Exception:
        return []
    return []


def _derive_chapter_spans_from_segments(
    ep_dir: Path,
    words: list[dict[str, Any]],
) -> dict[str, tuple[float, float]] | None:
    """Derive monotonic global `(t_start, t_end)` chapter spans from `script_segments.json` word counts."""
    seg_path = ep_dir / "script_segments.json"
    if not seg_path.is_file() or not words:
        return None
    try:
        seg_data = json.loads(seg_path.read_text(encoding="utf-8"))
        segments = seg_data.get("segments") or []
    except (OSError, json.JSONDecodeError):
        return None

    ch_word_counts: dict[int, int] = {}
    for seg in segments:
        if not isinstance(seg, dict) or seg.get("kind") != "narration":
            continue
        ch = seg.get("chapter")
        if ch is None:
            continue
        ch_int = int(ch)
        toks = [t for t in str(seg.get("ar") or "").split() if t.strip("،.؛:؟!«»()[]—-")]
        ch_word_counts[ch_int] = ch_word_counts.get(ch_int, 0) + len(toks)
    if not ch_word_counts:
        return None

    total_seg_words = sum(ch_word_counts.values())
    if total_seg_words <= 0:
        return None
    n_words = len(words)
    spans: dict[str, tuple[float, float]] = {}
    cum_seg = 0
    for ch_int in sorted(ch_word_counts):
        cnt = ch_word_counts[ch_int]
        idx_lo = min(n_words - 1, int(round((cum_seg / total_seg_words) * n_words)))
        cum_seg += cnt
        idx_hi = min(n_words - 1, max(idx_lo, int(round((cum_seg / total_seg_words) * n_words)) - 1))
        t_lo = float(words[idx_lo].get("start", 0.0))
        t_hi = float(words[idx_hi].get("end", words[idx_hi].get("start", t_lo)))
        spans[f"ch{ch_int:02d}"] = (round(t_lo, 4), round(max(t_lo, t_hi), 4))
    return spans


def _bv_slice_chapter_timelines_and_words(
    chapters_payload: dict[str, dict[str, Any]],
    words: Sequence[dict] | None,
    total_audio_dur: float,
    eff_out_dir: Path,
) -> tuple[dict[str, dict[str, Any]], dict[str, float]]:
    """Compute continuous chapter durations, slice per-chapter words, and write cues-chXX-asr.json."""
    normalized_words = [
        {
            "word": str(w.get("word") or w.get("text") or ""),
            "start": round(float(w["start"]), 4),
            "end": round(max(float(w["start"]), float(w.get("end", float(w["start"]) + 0.25))), 4),
        }
        for w in (words or ())
        if isinstance(w, dict) and "start" in w
    ]
    chapters_manifest: dict[str, dict[str, Any]] = {}
    chapter_durations: dict[str, float] = {}
    ordered_ids = list(chapters_payload.keys())
    cursor_t = 0.0
    for idx, ch_id in enumerate(ordered_ids):
        aligned = chapters_payload[ch_id]
        ends = [float(v.get("end", v["start"])) for v in aligned.values() if isinstance(v, dict) and "start" in v]
        ch_start = 0.0 if idx == 0 else cursor_t
        if idx + 1 < len(ordered_ids):
            next_aligned = chapters_payload[ordered_ids[idx + 1]]
            next_starts = [float(v["start"]) for v in next_aligned.values() if isinstance(v, dict) and "start" in v]
            ch_end = max(ch_start, min(next_starts)) if next_starts else (max(ch_start, max(ends)) if ends else ch_start)
        else:
            ch_end = max(ch_start, total_audio_dur, max(ends) if ends else ch_start)
        chapter_durations[ch_id] = max(0.0, ch_end - ch_start)
        cursor_t = ch_end
        is_last_ch = idx == (len(ordered_ids) - 1)
        ch_words = [
            w for w in normalized_words
            if w["start"] >= (ch_start - 1e-6)
            and (w["start"] <= ch_end + 1e-6 if is_last_ch else w["start"] < ch_end - 1e-6)
        ]
        ch_entry = {**aligned, "words": ch_words}
        chapters_manifest[ch_id] = ch_entry
        atomic_write_text(eff_out_dir / f"cues-{ch_id}-asr.json", json.dumps(ch_entry, ensure_ascii=False, indent=2))
    return chapters_manifest, chapter_durations


def build_chapter_alignment_manifest(
    words_path: str | Path,
    out_dir: str | Path | None = None,
    script_path: str | Path | None = None,
    audio_duration: float | None = None,
    *,
    episode: str | Path | None = None,
    repo_root: str | Path = REPO_ROOT,
) -> tuple[dict[str, Any], Path, Path]:
    """Align voiceover word timestamps to the episode script AND generate verified
    per-chapter ASR cue JSONs (`cues-chXX-asr.json`) plus unified `alignment-manifest.json`
    for deterministic frame-locked handoff into `SyncedChapterScene` (headless, no Manim required)."""
    root, ep_dir, ep_slug, ep_chapters = _bv_resolve_episode_chapters(episode, repo_root=repo_root)
    eff_out_dir = Path(out_dir) if out_dir is not None else _episode_build_dir(episode, repo_root=root)
    eff_script = Path(script_path) if script_path is not None else discover_episode_script(ep_dir, repo_root=root)

    eff_out_dir.mkdir(parents=True, exist_ok=True)
    ledger, ledger_path = audio_master.align_voiceover_cues(
        words_path,
        script_path=eff_script,
        audio_duration=audio_duration,
        out_ledger=eff_out_dir / "ledger.json",
    )
    words = audio_master.align_mod.load_words(words_path)
    chapter_word_cues = {
        f"ch{ch_num:02d}": _extract_chapter_word_cues(
            Path(anim_fname) if Path(anim_fname).is_absolute() else root / anim_fname,
            ch_num=ch_num,
            class_name=cls_name,
        )
        for ch_num, anim_fname, cls_name, _title in ep_chapters
    }
    seg_spans = _derive_chapter_spans_from_segments(ep_dir, words)
    chapters_payload = align_chapters_word_cues(chapter_word_cues, words, chapter_spans=seg_spans)
    match_summary = summarize_alignment_matches(chapters_payload)
    chapters_manifest, chapter_durations = _bv_slice_chapter_timelines_and_words(
        chapters_payload, words, float(ledger.get("audio_duration") or 0.0), eff_out_dir
    )
    manifest = {
        "episode": ep_slug,
        "source_words": str(Path(words_path).resolve()),
        "audio_duration": ledger["audio_duration"],
        "monotonic_cross_chapter": True,
        "match_summary": match_summary,
        "chapters": chapters_manifest,
        "chapter_timings": compute_chapter_crossfade_schedule(chapter_durations),
    }
    manifest_path = atomic_write_text(eff_out_dir / "alignment-manifest.json", json.dumps(manifest, ensure_ascii=False, indent=2))
    return manifest, manifest_path, ledger_path


# ---------------------------------------------------------------------------
# Captions & Chapter Rendering (Resumable + Parallel + Explicit Timeouts)
# ---------------------------------------------------------------------------

FFMPEG_LOCAL_PROTOCOL_WHITELIST = "file,pipe"


def _resolve_chapter_timeline_offsets(
    ep_chapters, ep_dir: Path, bdir: Path, chapter_local_max: dict[int, float], total_duration_s: float | None
) -> dict[int, tuple[float, float]]:
    offsets: dict[int, tuple[float, float]] = {}
    align_path = bdir / "chapter_alignment.json"
    if align_path.is_file():
        try:
            align_data = json.loads(align_path.read_text(encoding="utf-8"))
            for ch_entry in (align_data.get("chapters") or ()):
                if isinstance(ch_entry, dict) and ch_entry.get("chapter") is not None:
                    c_num = int(ch_entry["chapter"])
                    t0 = float(ch_entry.get("start_s", ch_entry.get("offset_s", 0.0)))
                    t1 = float(ch_entry.get("end_s", t0 + chapter_local_max.get(c_num, 1.0)))
                    if t1 > t0:
                        offsets[c_num] = (t0, t1)
        except (OSError, json.JSONDecodeError, TypeError, ValueError):
            offsets = {}
    if not offsets and (ep_dir / "script_segments.json").is_file():
        try:
            seg_data = json.loads((ep_dir / "script_segments.json").read_text(encoding="utf-8"))
            eff_total = float(total_duration_s if total_duration_s is not None else seg_data.get("timeline_duration_s", 0.0))
            ch_chars: dict[int, int] = {}
            for seg in (seg_data.get("segments") or ()):
                if isinstance(seg, dict) and seg.get("chapter") is not None:
                    c_num = int(seg["chapter"])
                    ch_chars[c_num] = ch_chars.get(c_num, 0) + max(1, len(str(seg.get("ar") or "")))
            total_ch = sum(ch_chars.values())
            if eff_total > 0.0 and total_ch > 0:
                cursor = 0.0
                for ch_num, _f, _c, _t in ep_chapters:
                    dur = eff_total * (ch_chars.get(ch_num, 0) / total_ch)
                    offsets[ch_num] = (cursor, cursor + dur)
                    cursor += dur
        except (OSError, json.JSONDecodeError, TypeError, ValueError):
            offsets = {}
    if not offsets:
        raw_total = sum(chapter_local_max.values())
        scale = (float(total_duration_s) / raw_total) if (total_duration_s and raw_total > 0) else 1.0
        cursor = 0.0
        for ch_num, _f, _c, _t in ep_chapters:
            dur = chapter_local_max.get(ch_num, 1.0) * scale
            offsets[ch_num] = (cursor, cursor + dur)
            cursor += dur
    return offsets


def extract_episode_shot_cuts(
    episode: str | Path | None = None,
    *,
    repo_root: str | Path = REPO_ROOT,
    total_duration_s: float | None = None,
) -> list[float]:
    """Deterministically extract global shot-cut timestamps from chapter drivers and episode timeline."""
    root, ep_dir, _ep_slug, ep_chapters = _bv_resolve_episode_chapters(episode, repo_root=repo_root)
    if not ep_chapters:
        return []
    bdir = _episode_build_dir(episode, repo_root=root)

    chapter_plates: dict[int, list[float]] = {}
    chapter_local_max: dict[int, float] = {}
    for ch_num, fname, cls_name, _title in ep_chapters:
        drv_path = (root / fname) if (root / fname).is_file() else (ep_dir / fname)
        plates: list[float] = []
        max_t, prev_shot_id = 0.0, ""
        for item in _extract_chapter_word_cues(drv_path, ch_num=ch_num, class_name=cls_name):
            if not isinstance(item, (list, tuple)) or len(item) < 3:
                continue
            key, t_val = str(item[0]), float(item[2])
            max_t = max(max_t, t_val)
            shot_id = key.split(":", 1)[0] if ":" in key else key.split(".", 1)[0]
            if (key.endswith(".plate") or (prev_shot_id and shot_id != prev_shot_id)) and t_val > 0.0:
                plates.append(t_val)
            prev_shot_id = shot_id
        chapter_plates[ch_num] = sorted(set(plates))
        chapter_local_max[ch_num] = max(max_t + 2.0, 1.0)

    offsets = _resolve_chapter_timeline_offsets(ep_chapters, ep_dir, bdir, chapter_local_max, total_duration_s)
    cuts: set[float] = set()
    for ch_num, _f, _c, _t in ep_chapters:
        t0, t1 = offsets.get(ch_num, (0.0, 0.0))
        if t0 > 0.0:
            cuts.add(round(t0, 3))
        local_span, ch_dur = chapter_local_max.get(ch_num, 1.0), max(0.0, t1 - t0)
        ratio = (ch_dur / local_span) if (local_span > 0 and ch_dur > 0) else 1.0
        for pt in chapter_plates.get(ch_num, ()):
            g_t = t0 + pt * ratio
            if t0 + 1e-3 < g_t < t1 - 1e-3:
                cuts.add(round(g_t, 3))
    return sorted(cuts)


def _sync_episode_chapters_from_srt(ep_dir: Path, ar_srt: Path, manifest_out: Path) -> None:
    """Resolve and sync chapter timestamps from rebuilt Arabic SRT when the episode defines cue anchors."""
    meta_path = ep_dir / "metadata_seo.md"
    src_cfg_path = ep_dir / "sources_config.json"
    ep_json_path = ep_dir / "episode.json"
    if not (meta_path.is_file() and src_cfg_path.is_file() and ep_json_path.is_file()):
        return
    from pipeline import sources_tool as st

    anchors = st._st_load_dir_chapter_anchors(ep_dir)
    if not anchors:
        return
    resolved_chapters = st.resolve_chapters_from_srt(ar_srt, anchors=anchors)
    release_chapters = ep_dir / "release_package" / "chapters.txt"
    st.sync_chapters_to_files(
        meta_path=meta_path,
        srt_path=ar_srt,
        manifest_path=manifest_out if manifest_out.is_file() else None,
        chapters_txt_path=release_chapters if release_chapters.parent.is_dir() else None,
        chapters=resolved_chapters,
        sources_config_path=src_cfg_path,
        chapter_anchors=anchors,
    )


def generate_captions(script_path=SCRIPT_PATH, out_dir=None, wps=2.35, *, episode=None, shot_cuts=None):
    """Build canonical bilingual AR+EN SRT, WebVTT, and TTML 1.0 captions.

    When ``script_segments.json`` exists alongside ``script_path`` (or for ``episode``),
    compiles canonical Arabic and English tracks via ``pipeline.localization_and_publish``
    preserving all SDH cues, 1:1 timestamp parity, paragraph-level TTML styles, and zero
    Arabic line-break violations. Falls back to ``audio_master.generate_captions_for_profile``
    for plain-text scripts without ``script_segments.json``.
    """
    target_dir = Path(out_dir) if out_dir is not None else (DELIVER_DIR / "captions")
    target_dir.mkdir(parents=True, exist_ok=True)
    script_p = Path(script_path)
    seg_path = script_p.parent / "script_segments.json"
    ep_slug = str(episode or (script_p.parent.name if seg_path.is_file() else DEFAULT_EPISODE_SLUG))
    if not seg_path.is_file() and episode is not None:
        cand = _episode_dist_dir(episode, repo_root=REPO_ROOT) / "script_segments.json"
        if cand.is_file():
            seg_path = cand
    eff_shot_cuts = shot_cuts
    if eff_shot_cuts is None and (episode is not None or seg_path.is_file()):
        try:
            eff_shot_cuts = extract_episode_shot_cuts(ep_slug, repo_root=REPO_ROOT) or None
        except Exception:
            eff_shot_cuts = None
    if seg_path.is_file():
        from pipeline import localization_and_publish as lap

        ar_srt = target_dir / "captions.ar.srt"
        ar_vtt = target_dir / "captions.ar.vtt"
        ar_ttml = target_dir / "captions.ar.ttml"
        en_srt = target_dir / "captions.en.srt"
        en_vtt = target_dir / "captions.en.vtt"
        en_ttml = target_dir / "captions.en.ttml"
        ar_rep = lap.compile_ar_captions_from_script(
            script_path=script_p,
            ar_srt_path=ar_srt,
            ar_vtt_path=ar_vtt,
            ar_ttml_path=ar_ttml,
            segments_path=seg_path,
            episode_slug=ep_slug,
            shot_cuts=eff_shot_cuts,
        )
        ep_dir = seg_path.parent
        is_episode_captions_dir = target_dir.resolve().parent == ep_dir.resolve()
        manifest_out = (
            ep_dir / "localization_manifest.json"
            if is_episode_captions_dir
            else target_dir / "localization_manifest.json"
        )
        if is_episode_captions_dir:
            _sync_episode_chapters_from_srt(ep_dir, ar_srt, manifest_out)
        lap.export_en_captions(
            ar_srt_path=ar_srt,
            en_srt_path=en_srt,
            en_vtt_path=en_vtt,
            manifest_path=manifest_out,
            metadata_seo_path=ep_dir / "metadata_seo.md",
            ar_vtt_path=ar_vtt,
            ar_ttml_path=ar_ttml,
            en_ttml_path=en_ttml,
            episode_slug=ep_slug,
            segments_path=seg_path,
            shot_cuts=eff_shot_cuts,
        )
        return ar_srt, ar_vtt, int(ar_rep["cue_count"]), []
    return audio_master.generate_captions_for_profile(
        script_path=script_path, out_dir=target_dir, stem="captions",
        max_cpl=42, max_cps=17.0, wps=wps, max_sec=None, para_pause=0.65,
        episode_slug=ep_slug, shot_cuts=eff_shot_cuts,
    )


def _ensure_repo_root_import_order() -> None:
    """Compatibility no-op: pipeline/ no longer mutates sys.path to work around template shadowing."""
    return None


_ensure_repo_root_importable = _ensure_repo_root_import_order


def _plate_resolution_for_mode(mode: str, *, profile: str | None = None) -> str:
    """Return canonical ``MANIM_PLATE_RESOLUTION`` preset matching the output target resolution.

    - 8K YouTube master (``8k``, ``8k60``, ``youtube-8k60``, ``master-8k``) -> ``"8k"`` (``7680x4320``)
    - 4K master (``master``, ``4k``, ``4k60``, ``2160p``, ``master-4k``) -> ``"4k"`` (``3840x2160``)
    - 1080p Facebook profile (``1080p``, ``1080p60``, ``facebook-1080p60``, ``facebook``, ``fb``) -> ``"1080p"`` (``1920x1080``)
    - Draft (``draft``, ``480p``) -> ``"480p"``
    - Preview (``preview``, ``720p``, default) -> ``"720p"``
    """
    m = str(mode or "preview").strip().lower()
    p = str(profile or "").strip().lower()
    if m in ("8k", "8k60", "youtube-8k60", "youtube-8k", "youtube", "master-8k"):
        return "8k"
    if p in ("facebook-1080p60", "facebook-1080p", "facebook", "fb"):
        return "1080p"
    if p in ("youtube-8k60", "youtube-8k", "youtube", "youtube-hevc", "youtube-h265", "8k"):
        return "8k"
    if m in ("master", "4k", "4k60", "2160p", "master-4k"):
        return "4k"
    if m in ("1080p", "1080p60", "facebook-1080p60", "facebook-1080p", "facebook", "fb"):
        return "1080p"
    if m in ("draft", "480p"):
        return "480p"
    return "720p"


def _manim_quality_spec(mode: str) -> tuple[str, int]:
    if mode in ("8k", "8k60", "youtube-8k60", "master-8k"):
        return "7680,4320", 60
    if mode == "master":
        return "3840,2160", 60
    if mode == "draft":
        return "854,480", 15
    return PREVIEW_PNG_MANIM_RES, 30


def _manim_quality_args(mode: str) -> list[str]:
    res, fps = _manim_quality_spec(mode)
    return ["-r", res, "--fps", str(fps)]


def _manim_quality_dir(
    mode: str | None = None,
    *,
    resolution: str | None = None,
    fps: int | None = None,
) -> str:
    """Return the exact deterministic Manim output quality directory name (e.g. `4320p60`, `2160p60`, `720p30`, `480p15`)."""
    if resolution is not None:
        parts = [p.strip() for p in str(resolution).split(",")]
        if len(parts) == 2 and parts[1].isdigit():
            h = int(parts[1])
            f = int(fps or 30)
            return f"{h}p{f}"
    if mode in ("8k", "8k60", "youtube-8k60", "master-8k"):
        return "4320p60"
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
    ext: str = "mp4",
) -> Path:
    """Resolve the exact Manim output video path deterministically without mtime scanning."""
    stem = Path(source_file).stem
    exact = media_root / "videos" / stem / quality_dir / f"{scene_name}.{ext}"
    if exact.is_file():
        return exact
    # Deterministic fallback within the exact file stem directory (never cross-file mtime scan)
    stem_dir = media_root / "videos" / stem
    if stem_dir.is_dir():
        candidates = sorted(stem_dir.glob(f"*/{scene_name}.{ext}"))
        if candidates:
            return candidates[-1]
    raise FileNotFoundError(f"Rendered video not found for {scene_name} at expected path {exact}")


def _chapter_owned_shot_tokens(
    repo_root: Path,
    episode: str | Path | None = None,
) -> dict[int, set[str]]:
    """Map each chapter number to its owned shot class names, module stems, and chapter tags."""
    _, by_file = discover_shot_classes(repo_root=repo_root, episode=episode)
    classes_by_stem: dict[str, set[str]] = {}
    for rel_name, entries in by_file.items():
        stem = Path(rel_name).stem
        cls_names = {cls_name for cls_name, _, _ in entries}
        classes_by_stem.setdefault(stem, set()).update(cls_names)

    ep_chapters = discover_episode_chapters(resolve_episode_dir(episode, repo_root=repo_root), repo_root=repo_root)
    tokens_by_chapter: dict[int, set[str]] = {}
    for ch_num, anim_fname, cls_name, _title in ep_chapters:
        tokens: set[str] = {
            cls_name,
            Path(anim_fname).stem,
            f"ch{ch_num:02d}",
        }
        for dep_fname in discover_chapter_shot_deps(ch_num, episode=episode, repo_root=repo_root):
            dep_stem = Path(dep_fname).stem
            tokens.add(dep_stem)
            tokens.update(classes_by_stem.get(dep_stem, ()))
        tokens_by_chapter[ch_num] = tokens
    return tokens_by_chapter


@dataclass
class ChapterHashContext:
    """Per-build cache of shared Python module digests, parsed manifests, and shot token maps.

    Eliminates re-reading and re-parsing shared modules and `media_manifest.json` 14 times
    per build inside `compute_chapter_content_hash()`.
    """

    repo_root: Path
    ep_dir: Path
    ep_slug: str
    ep_build_dir: Path
    ep_chapters: list[tuple[int, str, str, str]]
    shared_dep_files: list[Path]
    shared_digests: dict[Path, bytes]
    media_manifest_path: Path
    media_manifest_parsed: list[dict[str, Any]] | None = None
    media_manifest_raw: bytes | None = None
    tokens_by_chapter: dict[int, set[str]] = field(default_factory=dict)
    all_mapped_tokens: set[str] = field(default_factory=set)
    align_manifests_parsed: dict[Path, dict[str, Any] | None] = field(default_factory=dict)
    align_manifests_raw: dict[Path, bytes | None] = field(default_factory=dict)
    visual_assets_digest: bytes | None = None


_VISUAL_ASSET_SUBDIRS: tuple[str, ...] = ("brand", "emblems", "people", "products", "fonts", "icons")
_NON_ICON_VISUAL_SUBDIRS: tuple[str, ...] = ("brand", "emblems", "people", "products", "fonts")
_LARGE_ICONS_THRESHOLD = 256
_ICON_TOKEN_RE = re.compile(r"""['"]([A-Za-z0-9_./-]{2,80})['"]""")
_ICON_SEARCH_SUBDIRS: tuple[str, ...] = (
    "",
    "bootstrap",
    "brands",
    "fa_pro/duotone",
    "fa_pro/solid",
    "fa_pro/regular",
    "fa_pro/brands",
    "material/outlined",
    "material/rounded",
    "material/sharp",
)
_FILE_DIGEST_STAT_CACHE: dict[str, tuple[int, int, bytes]] = {}
_VISUAL_ASSETS_DIGEST_CACHE: dict[str, tuple[tuple[tuple[str, int, int], ...], bytes]] = {}
_ICONS_DIR_DIGEST_CACHE: dict[str, tuple[tuple[tuple[str, int, int], ...], bytes]] = {}
_ICONS_DIR_INDEX_CACHE: dict[str, tuple[tuple[tuple[str, int], ...], dict[str, Path]]] = {}
_EPISODE_REFERENCED_ICONS_CACHE: dict[
    tuple[str, str], tuple[tuple[tuple[str, int, int], ...], tuple[tuple[str, int], ...], tuple[tuple[str, Path], ...]],
] = {}


def _iter_visual_asset_entries(
    root: Path,
    *,
    subdirs: Sequence[str] = _VISUAL_ASSET_SUBDIRS,
) -> list[tuple[str, Path, int, int]]:
    """Fast recursive os.scandir walk over visual asset dirs returning sorted (rel, path, size, mtime_ns)."""
    entries: list[tuple[str, Path, int, int]] = []
    assets_root = root / "assets"
    if not assets_root.is_dir():
        return entries

    def _walk(dir_path: Path, rel_prefix: str) -> None:
        try:
            with os.scandir(dir_path) as it:
                for entry in it:
                    if entry.name.startswith("."):
                        continue
                    rel = f"{rel_prefix}/{entry.name}"
                    if entry.is_dir(follow_symlinks=False):
                        _walk(Path(entry.path), rel)
                    elif entry.is_file(follow_symlinks=True):
                        st = entry.stat(follow_symlinks=True)
                        entries.append((rel, Path(entry.path), st.st_size, st.st_mtime_ns))
        except OSError:
            return

    for sub in subdirs:
        sub_dir = assets_root / sub
        if sub_dir.is_dir():
            _walk(sub_dir, f"assets/{sub}")
    entries.sort(key=lambda item: item[0])
    return entries


def _digest_file_stat_cached(path: Path, size: int, mtime_ns: int) -> bytes:
    """Return SHA-256 digest bytes for `path`, cached by `(size, mtime_ns)`."""
    key = str(path)
    cached = _FILE_DIGEST_STAT_CACHE.get(key)
    if cached is not None and cached[0] == size and cached[1] == mtime_ns:
        return cached[2]
    digest = hashlib.sha256(path.read_bytes()).digest()
    _FILE_DIGEST_STAT_CACHE[key] = (size, mtime_ns, digest)
    return digest


def _icons_dir_is_large(icons_dir: Path, *, limit: int = _LARGE_ICONS_THRESHOLD) -> bool:
    """Return True if `icons_dir` contains more than `limit` files, stopping early once exceeded."""
    count = 0
    stack: list[Path] = [icons_dir]
    while stack:
        cur = stack.pop()
        try:
            with os.scandir(cur) as it:
                for entry in it:
                    if entry.name.startswith("."):
                        continue
                    if entry.is_dir(follow_symlinks=False):
                        stack.append(Path(entry.path))
                    elif entry.is_file(follow_symlinks=True):
                        count += 1
                        if count > limit:
                            return True
        except OSError:
            continue
    return False


def _dir_tree_mtime_signature(base_dir: Path, rel_prefix: str = "assets/icons") -> tuple[tuple[str, int], ...]:
    """Return sorted `(rel_dir, st_mtime_ns)` for `base_dir` and all non-hidden subdirectories."""
    sig: list[tuple[str, int]] = []
    stack: list[tuple[Path, str]] = [(base_dir, rel_prefix)]
    while stack:
        cur, rel = stack.pop()
        try:
            st = cur.stat()
            sig.append((rel, st.st_mtime_ns))
            with os.scandir(cur) as it:
                for entry in it:
                    if not entry.name.startswith(".") and entry.is_dir(follow_symlinks=False):
                        stack.append((Path(entry.path), f"{rel}/{entry.name}"))
        except OSError:
            continue
    sig.sort(key=lambda item: item[0])
    return tuple(sig)


def _get_icons_index(
    icons_dir: Path,
    *,
    dir_sig: tuple[tuple[str, int], ...] | None = None,
) -> tuple[tuple[tuple[str, int], ...], dict[str, Path]]:
    """Index all files under `icons_dir` once via `os.scandir`, cached by `_dir_tree_mtime_signature`."""
    resolved_root = icons_dir.resolve()
    cache_key = str(resolved_root)
    sig = dir_sig if dir_sig is not None else _dir_tree_mtime_signature(icons_dir)
    cached = _ICONS_DIR_INDEX_CACHE.get(cache_key)
    if cached is not None and cached[0] == sig:
        return sig, cached[1]

    index: dict[str, Path] = {}
    stack: list[tuple[Path, str]] = [(icons_dir, "")]
    while stack:
        cur, rel_prefix = stack.pop()
        try:
            with os.scandir(cur) as it:
                for entry in it:
                    name = entry.name
                    if name.startswith("."):
                        continue
                    rel = f"{rel_prefix}/{name}" if rel_prefix else name
                    try:
                        if entry.is_dir(follow_symlinks=False):
                            stack.append((Path(entry.path), rel))
                        elif entry.is_file(follow_symlinks=True):
                            p = Path(entry.path)
                            if entry.is_symlink():
                                try:
                                    rel = p.resolve().relative_to(resolved_root).as_posix()
                                except ValueError:
                                    continue
                            index[rel] = p
                    except OSError:
                        continue
        except OSError:
            continue

    _ICONS_DIR_INDEX_CACHE[cache_key] = (sig, index)
    return sig, index


def _discover_episode_referenced_icon_files(
    root: Path,
    episode_dir: Path,
    *,
    dir_sig: tuple[tuple[str, int], ...] | None = None,
) -> tuple[tuple[str, Path], ...]:
    """Discover icon files under `root/assets/icons/` referenced by episode chapters and shared components."""
    icons_dir = root / "assets" / "icons"
    if not icons_dir.is_dir():
        return ()

    source_files: list[Path] = []
    chapters_dir = episode_dir / "chapters"
    if chapters_dir.is_dir():
        source_files.extend(sorted(p for p in chapters_dir.glob("*.py") if p.is_file()))
    for extra in (episode_dir / "episode_config.py", episode_dir / "episode_facts.py"):
        if extra.is_file():
            source_files.append(extra)
    comp_dir = root / "components"
    if comp_dir.is_dir():
        source_files.extend(sorted(p for p in comp_dir.glob("*.py") if p.is_file()))

    src_sig_list: list[tuple[str, int, int]] = []
    for sf in source_files:
        try:
            st = sf.stat()
            src_sig_list.append((str(sf), st.st_size, st.st_mtime_ns))
        except OSError:
            continue
    src_sig = tuple(src_sig_list)
    eff_dir_sig, icon_index = _get_icons_index(icons_dir, dir_sig=dir_sig)

    cache_key = (str(root.resolve()), str(episode_dir.resolve()))
    cached = _EPISODE_REFERENCED_ICONS_CACHE.get(cache_key)
    if cached is not None and cached[0] == src_sig and cached[1] == eff_dir_sig:
        return cached[2]

    tokens: set[str] = set()
    for sf in source_files:
        try:
            text = sf.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue
        for m in _ICON_TOKEN_RE.finditer(text):
            tok = m.group(1).strip("/")
            if tok and ".." not in tok:
                tokens.add(tok)

    found: dict[str, Path] = {}
    for tok in sorted(tokens):
        candidates: list[str] = []
        if tok.startswith("assets/icons/"):
            candidates.append(tok[len("assets/icons/"):])
        elif "/" in tok:
            candidates.append(tok)
            if not tok.endswith((".svg", ".png")):
                candidates.append(f"{tok}.svg")
                candidates.append(f"{tok}.png")
        else:
            has_ext = tok.endswith((".svg", ".png"))
            for sub in _ICON_SEARCH_SUBDIRS:
                prefix = f"{sub}/" if sub else ""
                if has_ext:
                    candidates.append(f"{prefix}{tok}")
                else:
                    candidates.append(f"{prefix}{tok}.svg")
                    if sub in ("", "brands"):
                        candidates.append(f"{prefix}{tok}.png")
        for cand_rel in candidates:
            norm_rel = posixpath.normpath(cand_rel) if ("//" in cand_rel or "./" in cand_rel) else cand_rel
            if norm_rel.startswith(".."):
                continue
            hit = icon_index.get(norm_rel)
            if hit is not None:
                found[f"assets/icons/{norm_rel}"] = hit

    result = tuple(sorted(found.items(), key=lambda item: item[0]))
    _EPISODE_REFERENCED_ICONS_CACHE[cache_key] = (src_sig, eff_dir_sig, result)
    return result


def _bv_hash_asset_entries(prefix: bytes, entries: Iterable[tuple[str, Path, int, int]]) -> bytes:
    h = hashlib.sha256(prefix)
    for rel, p, size, mtime_ns in entries:
        h.update(rel.encode("utf-8"))
        h.update(b"\x00")
        h.update(_digest_file_stat_cached(p, size, mtime_ns))
        h.update(b"\x00")
    return h.digest()


def _icons_assets_digest(root: Path, *, episode_dir: Path | None = None) -> bytes:
    """Return a deterministic SHA-256 digest for `root/assets/icons/` without re-walking huge libraries."""
    icons_dir = root / "assets" / "icons"
    if not icons_dir.is_dir():
        return hashlib.sha256(b"icons:missing").digest()

    if not _icons_dir_is_large(icons_dir):
        return _bv_hash_asset_entries(b"icons:full\x00", _iter_visual_asset_entries(root, subdirs=("icons",)))

    if episode_dir is not None:
        dir_sig = _dir_tree_mtime_signature(icons_dir)
        scoped_entries: list[tuple[str, Path, int, int]] = []
        for rel, p in _discover_episode_referenced_icon_files(root, episode_dir, dir_sig=dir_sig):
            try:
                st = p.stat()
            except OSError:
                continue
            scoped_entries.append((rel, p, st.st_size, st.st_mtime_ns))
        return _bv_hash_asset_entries(b"icons:scoped\x00", scoped_entries)

    entries = _iter_visual_asset_entries(root, subdirs=("icons",))
    file_sig = tuple((rel, size, mtime_ns) for rel, _, size, mtime_ns in entries)
    cache_key = str(icons_dir.resolve())
    cached = _ICONS_DIR_DIGEST_CACHE.get(cache_key)
    if cached is not None and cached[0] == file_sig:
        return cached[1]

    digest = _bv_hash_asset_entries(b"icons:full\x00", entries)
    _ICONS_DIR_DIGEST_CACHE[cache_key] = (file_sig, digest)
    return digest


def _shared_visual_assets_digest(root: Path, *, episode_dir: Path | None = None) -> bytes:
    """Return a cached SHA-256 digest covering visual asset directories under `root/assets/`.

    Small directories (`brand`, `emblems`, `people`, `products`, `fonts`) are always stat-checked
    directly and cached by file-level `(rel, size, mtime_ns)` signatures. Large `assets/icons/`
    trees (>256 files) hash episode-referenced icon file contents when `episode_dir` is given, or
    full icon file contents cached by file-level `(rel, size, mtime_ns)` signatures otherwise,
    keeping build digests deterministic across checkouts and sensitive to in-place edits.
    """
    non_icon_entries = _iter_visual_asset_entries(root, subdirs=_NON_ICON_VISUAL_SUBDIRS)
    non_icon_sig = tuple((rel, size, mtime_ns) for rel, _, size, mtime_ns in non_icon_entries)
    cache_key = str(root.resolve())
    cached_non_icon = _VISUAL_ASSETS_DIGEST_CACHE.get(cache_key)
    if cached_non_icon is not None and cached_non_icon[0] == non_icon_sig:
        non_icon_digest = cached_non_icon[1]
    else:
        non_icon_digest = _bv_hash_asset_entries(b"", non_icon_entries)
        _VISUAL_ASSETS_DIGEST_CACHE[cache_key] = (non_icon_sig, non_icon_digest)

    icons_digest = _icons_assets_digest(root, episode_dir=episode_dir)
    return hashlib.sha256(non_icon_digest + b"\x00" + icons_digest).digest()


def _shared_python_dep_files(root: Path, ep_dir: Path) -> list[Path]:
    """Return the ordered list of shared Python modules hashed into every chapter build."""
    comp_dir = root / "components"
    component_files = (
        sorted(p for p in comp_dir.glob("*.py") if p.is_file())
        if comp_dir.is_dir()
        else [comp_dir / "sync.py"]
    )
    return [
        ep_dir / "chapters" / "drivers.py",
        ep_dir / "chapters" / "_helpers.py",
        ep_dir / "episode_config.py",
        ep_dir / "episode_facts.py",
        root / "pipeline" / "common.py",
        *component_files,
    ]


def _digest_dep_file(dep: Path) -> bytes:
    if dep.is_file():
        return hashlib.sha256(dep.read_bytes()).digest()
    return b"<missing>\n"


def _load_cached_json_manifest(path: Path) -> tuple[Any | None, bytes | None]:
    if not path.is_file():
        return None, None
    raw_bytes = path.read_bytes()
    try:
        parsed = json.loads(raw_bytes.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        return None, raw_bytes
    return parsed, raw_bytes


def build_chapter_hash_context(
    *,
    repo_root: str | Path = REPO_ROOT,
    episode: str | Path | None = None,
    alignment_path: str | Path | None = None,
) -> ChapterHashContext:
    """Precompute shared Python module SHA-256 digests and parse manifests ONCE per build."""
    root, ep_dir, ep_slug, ep_chapters = _bv_resolve_episode_chapters(episode, repo_root=repo_root)
    ep_build_dir = _episode_build_dir(episode, repo_root=root)

    shared_deps = _shared_python_dep_files(root, ep_dir)
    shared_digests: dict[Path, bytes] = {}
    for dep in shared_deps:
        if dep not in shared_digests:
            shared_digests[dep] = _digest_dep_file(dep)

    media_manifest_dep = root / "assets" / "media_manifest.json"
    mm_parsed, mm_raw = _load_cached_json_manifest(media_manifest_dep)
    if not (isinstance(mm_parsed, list) and all(isinstance(rec, dict) for rec in mm_parsed)):
        mm_parsed = None

    tokens_by_chapter: dict[int, set[str]] = {}
    all_mapped: set[str] = set()
    if mm_parsed is not None:
        tokens_by_chapter = _chapter_owned_shot_tokens(root, episode=episode)
        for toks in tokens_by_chapter.values():
            all_mapped.update(toks)

    align_parsed: dict[Path, dict[str, Any] | None] = {}
    align_raw: dict[Path, bytes | None] = {}
    align_candidates: list[Path] = [ep_build_dir / "alignment-manifest.json"]
    if alignment_path is not None:
        align_candidates.append(Path(alignment_path))
    for ap in align_candidates:
        if ap in align_raw:
            continue
        parsed_a, raw_a = _load_cached_json_manifest(ap)
        align_raw[ap] = raw_a
        align_parsed[ap] = (
            parsed_a if isinstance(parsed_a, dict) and isinstance(parsed_a.get("chapters"), dict) else None
        )

    return ChapterHashContext(
        repo_root=root,
        ep_dir=ep_dir,
        ep_slug=ep_slug,
        ep_build_dir=ep_build_dir,
        ep_chapters=ep_chapters,
        shared_dep_files=shared_deps,
        shared_digests=shared_digests,
        media_manifest_path=media_manifest_dep,
        media_manifest_parsed=mm_parsed,
        media_manifest_raw=mm_raw,
        tokens_by_chapter=tokens_by_chapter,
        all_mapped_tokens=all_mapped,
        align_manifests_parsed=align_parsed,
        align_manifests_raw=align_raw,
        visual_assets_digest=_shared_visual_assets_digest(root, episode_dir=ep_dir),
    )


def _project_media_manifest_for_chapter(
    manifest_path: Path,
    chapter_num: int,
    repo_root: Path,
    episode: str | Path | None = None,
    *,
    parsed_data: list[dict[str, Any]] | None = None,
    raw_fallback: bytes | None = None,
    tokens_by_chapter: dict[int, set[str]] | None = None,
    all_mapped: set[str] | None = None,
) -> bytes:
    """Return a deterministic chapter-scoped JSON projection of `assets/media_manifest.json`.

    Falls back to raw file bytes if the manifest is unreadable, malformed, or not a list of
    dict records. Shared (`realmedia`), empty-`shots`, or unmapped records are conservatively
    included in every chapter to guarantee sound cache invalidation.
    """
    if parsed_data is not None:
        data = parsed_data
    elif raw_fallback is not None:
        return raw_fallback
    else:
        raw_bytes = manifest_path.read_bytes()
        try:
            data = json.loads(raw_bytes.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            return raw_bytes
        if not isinstance(data, list) or not all(isinstance(rec, dict) for rec in data):
            return raw_bytes

    tok_map = (
        tokens_by_chapter
        if tokens_by_chapter is not None
        else _chapter_owned_shot_tokens(repo_root, episode=episode)
    )
    owned = tok_map.get(chapter_num, set())
    if all_mapped is None:
        all_mapped_set: set[str] = set()
        for toks in tok_map.values():
            all_mapped_set.update(toks)
    else:
        all_mapped_set = all_mapped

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
            if tok == "realmedia" or tok in owned or tok not in all_mapped_set:
                include = True
                break
        if include:
            selected.append(rec)

    return json.dumps(selected, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")


def _project_alignment_manifest_for_chapter(
    align_path: Path,
    chapter_num: int,
    *,
    parsed_data: dict[str, Any] | None = None,
    raw_fallback: bytes | None = None,
) -> bytes:
    """Return a deterministic chapter-scoped JSON projection of a multi-chapter alignment manifest.

    Projects only `chapters[chXX]` and `chapter_timings[chXX]` (matching `components/cues.py`).
    Falls back to raw file bytes for malformed JSON or flat legacy cue maps.
    """
    if parsed_data is not None:
        data = parsed_data
    elif raw_fallback is not None:
        return raw_fallback
    else:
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


def _bv_hash_single_dep(
    dep: Path,
    *,
    root: Path,
    chapter_num: int,
    episode: str | Path | None,
    shared_dep_set: set[Path],
    media_manifest_dep: Path,
    align_deps: set[Path],
    hash_context: ChapterHashContext | None,
) -> bytes:
    if dep in shared_dep_set:
        if hash_context is not None and dep in hash_context.shared_digests:
            return hash_context.shared_digests[dep]
        return _digest_dep_file(dep)
    if dep == media_manifest_dep:
        if hash_context is not None and hash_context.media_manifest_path == dep:
            if hash_context.media_manifest_raw is None:
                return b"<missing>\n"
            return _project_media_manifest_for_chapter(
                dep, chapter_num, root, episode=episode,
                parsed_data=hash_context.media_manifest_parsed,
                raw_fallback=hash_context.media_manifest_raw,
                tokens_by_chapter=hash_context.tokens_by_chapter,
                all_mapped=hash_context.all_mapped_tokens,
            )
        return _project_media_manifest_for_chapter(dep, chapter_num, root, episode=episode) if dep.is_file() else b"<missing>\n"
    if dep in align_deps:
        if hash_context is not None and dep in hash_context.align_manifests_raw:
            raw_a = hash_context.align_manifests_raw[dep]
            if raw_a is None:
                return b"<missing>\n"
            return _project_alignment_manifest_for_chapter(
                dep, chapter_num, parsed_data=hash_context.align_manifests_parsed.get(dep), raw_fallback=raw_a,
            )
        return _project_alignment_manifest_for_chapter(dep, chapter_num) if dep.is_file() else b"<missing>\n"
    return dep.read_bytes() if dep.is_file() else b"<missing>\n"


def compute_chapter_content_hash(
    chapter_num: int,
    mode: str = "preview",
    alignment_path: str | Path | None = None,
    repo_root: str | Path = REPO_ROOT,
    episode: str | Path | None = None,
    *,
    hash_context: ChapterHashContext | None = None,
    lossless: bool = True,
) -> str:
    """Compute a deterministic SHA-256 content hash for a chapter build."""
    if hash_context is not None:
        root, ep_dir, ep_slug = hash_context.repo_root, hash_context.ep_dir, hash_context.ep_slug
        ep_build_dir, ep_chapters, shared_deps = hash_context.ep_build_dir, hash_context.ep_chapters, hash_context.shared_dep_files
    else:
        root, ep_dir, ep_slug, ep_chapters = _bv_resolve_episode_chapters(episode, repo_root=repo_root)
        ep_build_dir = _episode_build_dir(episode, repo_root=root)
        shared_deps = _shared_python_dep_files(root, ep_dir)

    match = [c for c in ep_chapters if c[0] == chapter_num]
    if not match:
        raise ValueError(f"Unknown chapter number: {chapter_num} for episode {ep_slug!r}")
    _, anim_fname, cls_name, _title = match[0]

    eff_plate_res = os.environ.get("MANIM_PLATE_RESOLUTION", "").strip() or _plate_resolution_for_mode(mode)
    h = hashlib.sha256()
    h.update(f"episode={ep_slug}|chapter={chapter_num}|cls={cls_name}|mode={mode}|plate_res={eff_plate_res}|lossless={int(bool(lossless))}\n".encode())

    media_manifest_dep = root / "assets" / "media_manifest.json"
    default_align_dep = ep_build_dir / "alignment-manifest.json"
    explicit_align_dep = Path(alignment_path) if alignment_path is not None else None
    align_deps = {default_align_dep} | ({explicit_align_dep} if explicit_align_dep is not None else set())
    shared_dep_set = set(shared_deps)

    dep_files: list[Path] = [
        root / anim_fname,
        *[root / sname for sname in discover_chapter_shot_deps(chapter_num, episode=episode, repo_root=root)],
        *shared_deps,
        media_manifest_dep,
        default_align_dep,
        ep_build_dir / f"cues-ch{chapter_num:02d}-asr.json",
        ep_build_dir / f"cues-ch{chapter_num:02d}.json",
        *([explicit_align_dep] if explicit_align_dep is not None else []),
    ]

    seen_deps: set[Path] = set()
    for dep in dep_files:
        if dep in seen_deps:
            continue
        seen_deps.add(dep)
        try:
            rel_label = str(dep.relative_to(root))
        except ValueError:
            rel_label = dep.name
        h.update(f"file={rel_label}\n".encode())
        h.update(_bv_hash_single_dep(
            dep, root=root, chapter_num=chapter_num, episode=episode,
            shared_dep_set=shared_dep_set, media_manifest_dep=media_manifest_dep,
            align_deps=align_deps, hash_context=hash_context,
        ))
    h.update(b"visual_assets_digest\x00")
    h.update(
        hash_context.visual_assets_digest
        if (hash_context is not None and hash_context.visual_assets_digest is not None)
        else _shared_visual_assets_digest(root, episode_dir=ep_dir)
    )
    return h.hexdigest()


def load_build_state(state_path: str | Path = DEFAULT_STATE_PATH) -> dict[str, Any]:
    """Load persisted chapter build state, safely recovering from corrupt or malformed JSON."""
    p = Path(state_path)
    if not p.is_file():
        return {"chapters": {}}
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
        if isinstance(data, dict) and isinstance(data.get("chapters"), dict):
            cleaned = {
                str(k): v
                for k, v in data["chapters"].items()
                if isinstance(v, dict) and isinstance(v.get("status"), str)
            }
            return {**data, "chapters": cleaned}
    except (json.JSONDecodeError, OSError, UnicodeDecodeError):
        pass
    return {"chapters": {}}


def save_build_state(state: dict[str, Any], state_path: str | Path = DEFAULT_STATE_PATH) -> Path:
    return atomic_write_text(state_path, json.dumps(state, ensure_ascii=False, indent=2))


def is_chapter_output_valid(output_path: str | Path | None) -> bool:
    if not output_path:
        return False
    p = Path(output_path)
    return p.is_file() and p.stat().st_size > 0


def _state_key(
    chapter_num: int,
    mode: str,
    episode: str | Path | None = None,
    *,
    lossless: bool = True,
) -> str:
    slug = _episode_slug(episode)
    fmt_tag = "lossless" if lossless else "lossy"
    return f"{slug}:ch{chapter_num:02d}:{mode}:{fmt_tag}"


def _record_chapter_state(
    state: dict | None,
    st_path: Path,
    *,
    ep_slug: str,
    chapter_num: int,
    mode: str,
    episode: str | Path | None,
    content_hash: str,
    status: str,
    output: str | Path | None = None,
    error: str | None = None,
    lossless: bool = True,
) -> dict:
    """Record a chapter build outcome (`ok` or `failed`) in build state and persist atomically."""
    if state is None:
        state = load_build_state(st_path)
    entry: dict[str, object] = {
        "episode": ep_slug,
        "chapter": chapter_num,
        "mode": mode,
        "lossless": bool(lossless),
        "hash": content_hash,
        "status": status,
    }
    if output is not None:
        entry["output"] = str(output)
    if error is not None:
        entry["error"] = error
    state["chapters"][_state_key(chapter_num, mode, episode=episode, lossless=lossless)] = entry
    save_build_state(state, st_path)
    return state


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
    episode: str | Path | None = None,
    precomputed_hash: str | None = None,
    lossless: bool = True,
) -> Path:
    """Render a single animated chapter via Manim with explicit timeout, deterministic
    audio-alignment handoff, atomic output promotion, optional lossless intermediate
    output (`lossless=True`), and episode-scoped `--resume` skipping."""
    root, _ep_dir, ep_slug, ep_chapters = _bv_resolve_episode_chapters(episode, repo_root=repo_root)
    match = [c for c in ep_chapters if c[0] == chapter_num]
    if not match:
        raise ValueError(f"Unknown chapter number: {chapter_num} for episode {ep_slug!r}")
    _, fname, cls_name, _title = match[0]
    st_path = Path(state_path) if state_path is not None else _episode_state_path(episode, repo_root=root)
    s_key = _state_key(chapter_num, mode, episode=episode, lossless=lossless)

    content_hash = (
        precomputed_hash
        if precomputed_hash is not None
        else compute_chapter_content_hash(
            chapter_num, mode=mode, alignment_path=alignment_path, repo_root=root, episode=episode, lossless=lossless,
        )
    )

    if resume:
        state = load_build_state(st_path)
        rec = state["chapters"].get(s_key)
        if _bv_is_resume_hit(rec, content_hash, lossless=lossless):
            print(f"[build_video] resume: skipping up-to-date {cls_name} ({mode}) -> {rec['output']}")
            return Path(rec["output"])

    env = dict(os.environ)
    if not env.get("MANIM_PLATE_RESOLUTION"):
        env["MANIM_PLATE_RESOLUTION"] = _plate_resolution_for_mode(mode)
    if alignment_path is not None:
        ap = Path(alignment_path)
        if not ap.is_file():
            raise FileNotFoundError(f"Alignment manifest not found: {ap}")
        env[ALIGNMENT_ENV_VAR] = str(ap.resolve())
    else:
        default_manifest = _episode_build_dir(episode, repo_root=root) / "alignment-manifest.json"
        if default_manifest.is_file():
            env[ALIGNMENT_ENV_VAR] = str(default_manifest.resolve())

    out_ext = "mov" if lossless else "mp4"
    src_path = Path(fname)
    if not src_path.is_absolute():
        src_path = root / src_path
    cmd = _bv_manim_cmd(mode, src_path, cls_name, lossless=lossless)
    print(f"[build_video] running: {' '.join(cmd)}")
    try:
        run_subprocess(cmd, cwd=str(root), env=env, check=True, capture_output=False, on_error="raise", timeout=timeout)
        media_root = root / "media"
        rendered = _expected_manim_video_path(media_root, fname, cls_name, _manim_quality_dir(mode), ext=out_ext)
        if output_dir is not None:
            dest = Path(output_dir) / f"{cls_name}.{out_ext}"
            final_path = atomic_copy_file(rendered, dest)
        else:
            final_path = rendered
    except Exception as exc:
        if resume or state_path is not None:
            _record_chapter_state(
                None, st_path, ep_slug=ep_slug, chapter_num=chapter_num, mode=mode,
                episode=episode, content_hash=content_hash, status="failed", error=str(exc), lossless=lossless,
            )
        raise

    if resume or state_path is not None:
        _record_chapter_state(
            None, st_path, ep_slug=ep_slug, chapter_num=chapter_num, mode=mode,
            episode=episode, content_hash=content_hash, status="ok", output=final_path, lossless=lossless,
        )
    return final_path


def _render_chapter_worker(task: tuple) -> tuple[int, str, str]:
    """Top-level picklable worker for `ProcessPoolExecutor` parallel chapter builds."""
    episode = None
    if len(task) == 9:
        chapter_num, mode, alignment_path, output_dir, timeout, repo_root, content_hash, lossless, episode = task
    elif len(task) == 8:
        chapter_num, mode, alignment_path, output_dir, timeout, repo_root, content_hash, lossless = task
    else:
        chapter_num, mode, alignment_path, output_dir, timeout, repo_root, content_hash = task
        lossless = False
    out_path = render_chapter(
        chapter_num,
        mode=mode,
        resume=False,
        alignment_path=alignment_path,
        state_path=None,
        output_dir=output_dir,
        timeout=timeout,
        repo_root=repo_root,
        episode=episode,
        precomputed_hash=content_hash,
        lossless=lossless,
    )
    return chapter_num, str(out_path), content_hash


def _dispatch_chapter_renders(
    to_build: list[int], *, workers: int, mode: str, alignment_path, out_dir: Path,
    timeout: float, root: Path, hashes: dict[int, str], lossless: bool, episode,
    render_fn: Callable[..., Path] | None, record: Callable[..., None],
) -> None:
    if workers == 1:
        for num in to_build:
            try:
                vp = (
                    Path(render_fn(num, mode=mode)) if render_fn is not None
                    else render_chapter(
                        num, mode=mode, resume=False, alignment_path=alignment_path,
                        state_path=None, output_dir=out_dir, timeout=timeout, repo_root=root,
                        episode=episode, precomputed_hash=hashes[num], lossless=lossless,
                    )
                )
                record(num, ok_path=vp, ch_hash=hashes[num])
            except Exception as exc:
                record(num, err=exc)
        return
    pool_cls = concurrent.futures.ProcessPoolExecutor if render_fn is None else concurrent.futures.ThreadPoolExecutor
    with pool_cls(max_workers=min(int(workers), len(to_build))) as pool:
        fut_map = (
            {pool.submit(_render_chapter_worker, (num, mode, alignment_path, out_dir, timeout, root, hashes[num], lossless, episode)): num for num in to_build}
            if render_fn is None else {pool.submit(render_fn, num, mode=mode): num for num in to_build}
        )
        for fut in concurrent.futures.as_completed(fut_map):
            num = fut_map[fut]
            try:
                if render_fn is None:
                    _n, out_str, ch_hash = fut.result()
                    record(num, ok_path=Path(out_str), ch_hash=ch_hash)
                else:
                    record(num, ok_path=Path(fut.result()), ch_hash=hashes[num])
            except Exception as exc:
                record(num, err=exc)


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
    episode: str | Path | None = None,
    render_fn: Callable[..., Path] | None = None,
    lossless: bool = True,
) -> list[Path]:
    """Render chapters with bounded parallelism, deterministic ordering, and atomic `--resume` tracking."""
    root, _ep_dir, ep_slug, ep_chapters = _bv_resolve_episode_chapters(episode, repo_root=repo_root)
    nums = list(chapter_nums) if chapter_nums is not None else [c[0] for c in ep_chapters]
    _bv_validate_workers(workers)
    st_path = Path(state_path) if state_path is not None else _episode_state_path(episode, repo_root=root)
    out_dir = Path(output_dir) if output_dir is not None else (_episode_build_dir(episode, repo_root=root) / "chapters" / mode)

    state = load_build_state(st_path)
    results, hashes, to_build, failures = {}, {}, [], {}
    hash_ctx = build_chapter_hash_context(repo_root=root, episode=episode, alignment_path=alignment_path)
    for num in nums:
        ch_hash = compute_chapter_content_hash(
            num, mode=mode, alignment_path=alignment_path, repo_root=root,
            episode=episode, hash_context=hash_ctx, lossless=lossless,
        )
        hashes[num] = ch_hash
        rec = state["chapters"].get(_state_key(num, mode, episode=episode, lossless=lossless))
        if resume and _bv_is_resume_hit(rec, ch_hash, lossless=lossless):
            print(f"[build_video] resume: skipping up-to-date Chapter{num:02d} ({mode})")
            results[num] = Path(rec["output"])
        else:
            to_build.append(num)

    def _record(num: int, *, ok_path: Path | None = None, ch_hash: str | None = None, err: Exception | None = None) -> None:
        if ok_path is not None:
            results[num] = ok_path
            _record_chapter_state(state, st_path, ep_slug=ep_slug, chapter_num=num, mode=mode, episode=episode, content_hash=ch_hash or hashes[num], status="ok", output=ok_path, lossless=lossless)
        else:
            failures[num] = str(err)
            _record_chapter_state(state, st_path, ep_slug=ep_slug, chapter_num=num, mode=mode, episode=episode, content_hash=hashes[num], status="failed", error=str(err), lossless=lossless)

    if to_build:
        _dispatch_chapter_renders(
            to_build, workers=workers, mode=mode, alignment_path=alignment_path, out_dir=out_dir,
            timeout=timeout, root=root, hashes=hashes, lossless=lossless, episode=episode,
            render_fn=render_fn, record=_record,
        )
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
    fps: int = 60,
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
        fps=fps,
        timeout=timeout,
        probe_timeout=probe_timeout,
    )


def build_master_sfx_timeline(
    chapter_videos: Sequence[str | Path] | None = None,
    *,
    chapter_nums: Sequence[int] | None = None,
    build_dir: str | Path | None = None,
    out_path: str | Path | None = None,
    xfade_dur: float = 0.45,
    add_chapter_transitions: bool = True,
    probe_timeout: float = DEFAULT_FFPROBE_TIMEOUT,
    episode: str | Path | None = None,
    repo_root: str | Path = REPO_ROOT,
) -> tuple[dict[str, Any], Path]:
    """Merge real per-chapter `sfx-chXX.timeline.json` files using exact crossfade offsets
    via `audio_master.merge_chapter_sfx_timelines()` (never fake 60s intervals)."""
    root, _ep_dir, _ep_slug, ep_chapters = _bv_resolve_episode_chapters(episode, repo_root=repo_root)
    bdir = Path(build_dir) if build_dir is not None else _episode_build_dir(episode, repo_root=root)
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
    for ch_num, _fname, _cls_name, _title in ep_chapters:
        vp = vid_by_chapter.get(ch_num)
        if vp is not None and vp.is_file():
            probe_targets.append((ch_num, vp))

    probed_durations: dict[int, float] = {}
    if len(probe_targets) > 1:
        max_w = min(8, len(probe_targets))
        with concurrent.futures.ThreadPoolExecutor(max_workers=max_w) as pool:
            durs = list(pool.map(lambda item: audio_master.probe_media_duration(item[1], timeout=probe_timeout), probe_targets))
        for (ch_num, _vp), dur_val in zip(probe_targets, durs):
            probed_durations[ch_num] = dur_val
    elif len(probe_targets) == 1:
        ch_num, vp = probe_targets[0]
        probed_durations[ch_num] = audio_master.probe_media_duration(vp, timeout=probe_timeout)

    chapter_specs: list[dict[str, Any]] = []
    for ch_num, _fname, _cls_name, _title in ep_chapters:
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

    if not chapter_specs and ep_chapters:
        ledger_p = bdir / "ledger.json"
        total_dur = 0.0
        if ledger_p.is_file():
            try:
                total_dur = float(json.loads(ledger_p.read_text(encoding="utf-8")).get("audio_duration") or 0.0)
            except (json.JSONDecodeError, OSError, ValueError):
                total_dur = 0.0
        per_ch = max(10.0, total_dur / len(ep_chapters)) if total_dur > 0 else 45.0
        for ch_num, _fname, _cls_name, _title in ep_chapters:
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

# Canonical AST shot discovery (`discover_shot_classes`) is imported from `pipeline.shot_discovery` above.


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
    res = run_subprocess(["git", *args], cwd=str(repo_root), check=False, timeout=timeout)
    return res.returncode, res.stdout


def detect_modified_shots(base_ref=None, repo_root=REPO_ROOT, episode: str | Path | None = None):
    """Detect shots*.py Scene subclasses modified in git diff (working tree or branch).

    When base_ref is omitted:
      1. Inspects working-tree/staged changes against HEAD + untracked shots*.py files.
      2. If working tree has no shots*.py edits, inspects commits on HEAD since merge-base
         with origin/main (or main).
    """
    root = Path(repo_root)
    ep_dir = resolve_episode_dir(episode, repo_root=root)
    _, by_file = discover_shot_classes(repo_root=root, episode=episode)
    matched = []
    seen = set()

    def _add(pairs):
        for pair in pairs:
            if pair not in seen:
                seen.add(pair)
                matched.append(pair)

    try:
        ep_rel = ep_dir.relative_to(root).as_posix()
    except ValueError:
        ep_rel = f"videos/{_episode_slug(episode, repo_root=root)}"
    if _is_default_episode(episode, repo_root=root):
        _shot_globs = (f"{ep_rel}/chapters/shots*.py", "chapters/shots*.py", "shots*.py")
    else:
        _shot_globs = (f"{ep_rel}/chapters/shots*.py", f"{ep_rel}/shots*.py")
    # Untracked shots*.py files count as modified
    rc_untracked, out_untracked = _git_run(["ls-files", "--others", "--exclude-standard", "--", *_shot_globs], repo_root=repo_root)
    if rc_untracked == 0:
        for rel in out_untracked.splitlines():
            fname = rel.strip()
            if fname in by_file:
                _add([(fname, cls_name) for cls_name, _, _ in by_file[fname]])

    if base_ref:
        ref_s = str(base_ref).strip()
        if ref_s.startswith("-"):
            raise ValueError(f"Unsafe git base_ref {base_ref!r}: leading '-' option injection is forbidden")
        rc, diff_out = _git_run(["diff", "-M", "--unified=0", ref_s, "--", *_shot_globs], repo_root=repo_root)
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
                rc_br, diff_br = _git_run(["diff", "-M", "--unified=0", f"{mb_sha}..HEAD", "--", *_shot_globs], repo_root=repo_root)
                if rc_br == 0 and diff_br:
                    _add(parse_git_diff_modified_shots(diff_br, by_file))
            break
    return matched


def resolve_smoke_targets(
    shots=None,
    modified_only=True,
    base_ref=None,
    repo_root=REPO_ROOT,
    episode: str | Path | None = None,
):
    """Resolve smoke-render targets respecting explicit --shots or --modified-only git-diff filtering."""
    shot_names = parse_shot_list(shots)
    is_default = _is_default_episode(episode, repo_root=repo_root)
    if shot_names:
        by_name, _ = discover_shot_classes(repo_root=repo_root, episode=episode)
        unknown = [s for s in shot_names if s not in by_name]
        if unknown:
            raise ValueError(f"Unknown shot class(es): {', '.join(unknown)}")
        return [(by_name[s][0], s, f"smoke_{s}.png") for s in shot_names]

    def _default_episode_smoke() -> list[tuple[str, str, str]]:
        if is_default:
            return list(DEFAULT_SMOKE_TARGETS)
        by_name, _ = discover_shot_classes(repo_root=repo_root, episode=episode)
        return [(fname, cls_name, f"smoke_{cls_name}.png") for cls_name, (fname, _, _) in list(by_name.items())[:3]]

    if modified_only:
        mod_shots = detect_modified_shots(base_ref=base_ref, repo_root=repo_root, episode=episode)
        if len(mod_shots) > 12:
            return _default_episode_smoke()
        return [(fname, cls_name, f"smoke_{cls_name}.png") for fname, cls_name in mod_shots]

    return _default_episode_smoke()


def render_shot(
    shot_name: str,
    mode: str = "preview",
    *,
    section: str | None = None,
    timeout: float = DEFAULT_SHOT_RENDER_TIMEOUT,
    repo_root: str | Path = REPO_ROOT,
    episode: str | Path | None = None,
    media_dir: str | Path | None = None,
) -> Path:
    """Render a single shot Scene via Manim without rendering untouched shots.

    When `media_dir` is provided, Manim writes intermediate cache files to `media_dir`
    and the finished MP4 is atomically promoted to the canonical `media/videos/<stem>/<quality>/<shot>.mp4` path.
    """
    root = Path(repo_root)
    by_name, _ = discover_shot_classes(repo_root=root, episode=episode)
    if shot_name not in by_name:
        raise ValueError(f"Unknown shot class: {shot_name}")
    fname, _, _ = by_name[shot_name]
    cmd = _bv_manim_cmd(mode, root / fname, shot_name, save_sections=bool(section), media_dir=media_dir)
    print(f"[build_video] running: {' '.join(cmd)}")
    env = dict(os.environ)
    if not env.get("MANIM_PLATE_RESOLUTION"):
        env["MANIM_PLATE_RESOLUTION"] = _plate_resolution_for_mode(mode)
    run_subprocess(cmd, cwd=str(root), env=env, check=True, capture_output=False, on_error="raise", timeout=timeout)
    quality_dir = _manim_quality_dir(mode)
    effective_media = Path(media_dir) if media_dir is not None else (root / "media")
    rendered = _expected_manim_video_path(effective_media, fname, shot_name, quality_dir)
    if media_dir is not None:
        canonical = root / "media" / "videos" / Path(fname).stem / quality_dir / f"{shot_name}.mp4"
        if rendered.resolve() != canonical.resolve():
            return atomic_copy_file(rendered, canonical)
    return rendered


def render_shots_parallel(
    shot_names: Sequence[str],
    mode: str = "preview",
    *,
    section: str | None = None,
    workers: int = 1,
    timeout: float = DEFAULT_SHOT_RENDER_TIMEOUT,
    repo_root: str | Path = REPO_ROOT,
    episode: str | Path | None = None,
) -> list[Path]:
    """Render multiple shot Scenes sequentially (`workers == 1`) or concurrently (`workers > 1`)
    in isolated per-shot temporary media directories, returning canonical MP4 paths in input order."""
    _bv_validate_workers(workers)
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
        if episode is not None and "episode" in sig_params:
            call_kwargs["episode"] = episode
        if workers > 1 and "media_dir" in sig_params:
            with tempfile.TemporaryDirectory(prefix=f"manim_shot_{shot_name}_") as tmp_dir:
                call_kwargs["media_dir"] = Path(tmp_dir)
                return render_shot(shot_name, **call_kwargs)
        return render_shot(shot_name, **call_kwargs)

    return _run_batch_parallel(names, _render_one, workers=workers, key_fn=str)


def resolve_section_targets(
    section: str,
    repo_root: str | Path = REPO_ROOT,
    *,
    episode: str | Path | None = None,
) -> list[str]:
    """Resolve a `--section` selector (exact shot name, substring, or chapter tag like `ch01`)
    into matching shot class names."""
    token = str(section or "").strip()
    if not token:
        return []
    by_name, by_file = discover_shot_classes(repo_root=repo_root, episode=episode)
    if token in by_name:
        return [token]
    low = token.lower()
    m_ch = re.match(r"^(?:ch|chapter)?0?(\d{1,2})$", low)
    if m_ch:
        ch_num = int(m_ch.group(1))
        deps = discover_chapter_shot_deps(ch_num, episode=episode, repo_root=repo_root)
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
    return atomic_write_text(state_path, json.dumps(payload, ensure_ascii=False, indent=2))


def clear_error_state(state_path: str | Path = DEFAULT_ERROR_STATE_PATH) -> bool:
    """Remove a stale error state JSON file on recovery. Returns True if removed."""
    p = Path(state_path)
    if p.is_file():
        p.unlink(missing_ok=True)
        return True
    return False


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
    structured error diagnostics to `error_state_path` (`build/last_error.json` by default)
    and clearing stale error files automatically upon recovery.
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
            changed = sorted(p for p, sig in curr.items() if prev.get(p) != sig)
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
                else:
                    clear_error_state(err_path)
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
    """Draw 16:9 SMPTE 80% safe-area guides and center crosshair onto PNG."""
    from PIL import Image, ImageDraw

    with safe_open_image(image_path) as _base_raw:
        base = _base_raw.convert("RGBA")
        w, h = base.size
        overlay = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        draw = ImageDraw.Draw(overlay)

        # 16:9 SMPTE 80% safe-area & center crosshair guides
        mx = int(round(w * 0.10))
        my = int(round(h * 0.10))
        draw.rectangle([(mx, my), (w - mx, h - my)], outline=(16, 185, 129, 230), width=max(2, w // 480))
        draw.line([(w // 2, 0), (w // 2, h)], fill=(56, 189, 248, 120), width=1)
        draw.line([(0, h // 2), (w, h // 2)], fill=(56, 189, 248, 120), width=1)

        composited = Image.alpha_composite(base, overlay).convert("RGB")
        atomic_save_image(composited, out_path)
    return out_path


def _compute_visual_diff(current_path: Path, baseline_path: Path, diff_out_path: Path) -> dict[str, Any]:
    """Compute vectorized pixel-level visual diff metrics and write a highlighted diff PNG."""
    import numpy as np
    from PIL import Image

    with safe_open_image(current_path) as _cur_raw, safe_open_image(baseline_path) as _base_raw:
        cur_img = _cur_raw.convert("RGB")
        base_img = _base_raw.convert("RGB")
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
        atomic_save_image(Image.fromarray(amplified_arr, mode="RGB"), diff_out_path)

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


def _is_repo_shot_images_path(path: Path) -> bool:
    """Return True when `path` targets a repo-stored `videos/<episode>/clips/` PNG."""
    parts = path.parts
    for idx in range(len(parts) - 2):
        if parts[idx] == "videos" and parts[idx + 2] in ("images", "clips"):
            return True
    return False


def _atomic_save_png_resized(src: Path, dest: Path, max_size: tuple[int, int]) -> Path:
    """Atomically write `src` as an HD-capped PNG (Lanczos downscale only when larger) with sRGB cICP."""
    from PIL import Image

    max_w, max_h = int(max_size[0]), int(max_size[1])
    with safe_open_image(src) as im:
        if im.width <= max_w and im.height <= max_h and src.suffix.lower() == ".png":
            return _bv_write_cicp_png_copy(src, dest)
        resized = im.copy()
        if resized.width > max_w or resized.height > max_h:
            resized.thumbnail((max_w, max_h), Image.Resampling.LANCZOS)
        buf = io.BytesIO()
        resized.save(buf, format="PNG", optimize=True)
    tagged = inject_png_cicp_bytes(buf.getvalue(), PNG_CICP_SRGB_PAYLOAD)
    return atomic_write_bytes(dest, tagged)


def _extract_video_frame_png(
    src: Path, dest: Path, kind: str, value: float, effective_max_res: tuple[int, int] | None, *, timeout: float, frame_spec
) -> None:
    scale_filter = (
        f"scale=min(iw\\,{int(effective_max_res[0])}):min(ih\\,{int(effective_max_res[1])})"
        ":force_original_aspect_ratio=decrease:flags=lanczos"
        if effective_max_res is not None else None
    )
    safe_src, safe_dest = safe_ffmpeg_io_path(src, label="video"), safe_ffmpeg_io_path(dest, label="frame_out")
    if kind == "index":
        vf = f"select=eq(n\\,{int(value)})" + (f",{scale_filter}" if scale_filter else "")
        cmd = ["ffmpeg", "-hide_banner", "-v", "error", "-y", "-protocol_whitelist", FFMPEG_LOCAL_PROTOCOL_WHITELIST, "-i", safe_src, "-vf", vf, "-fps_mode", "vfr", "-frames:v", "1", safe_dest]
    else:
        cmd = ["ffmpeg", "-hide_banner", "-v", "error", "-y", "-protocol_whitelist", FFMPEG_LOCAL_PROTOCOL_WHITELIST, "-ss", f"{float(value):.3f}", "-i", safe_src]
        if scale_filter:
            cmd.extend(["-vf", scale_filter])
        cmd.extend(["-frames:v", "1", safe_dest])
    run_subprocess(cmd, check=True, capture_output=False, on_error="raise", timeout=timeout)
    if not dest.is_file() or dest.stat().st_size == 0:
        raise RuntimeError(f"Failed to extract frame {frame_spec!r} from {src}")


def inspect_frame(
    source_path: str | Path,
    frame_spec: str | int | float = 0,
    out_path: str | Path | None = None,
    *,
    layout_overlay: bool = False,
    visual_diff_baseline: str | Path | None = None,
    max_resolution: tuple[int, int] | None = None,
    timeout: float = DEFAULT_FFMPEG_TIMEOUT,
) -> dict[str, Any]:
    """Extract an exact frame (by index N or timestamp) from a rendered video (or inspect a PNG),
    optionally draw SMPTE 16:9 safe-zone overlays, and optionally compute a pixel-level visual diff."""
    src = Path(source_path)
    if not src.is_file():
        raise FileNotFoundError(f"Frame inspection source not found: {src}")
    kind, value = _parse_frame_spec(frame_spec)
    dest = Path(out_path) if out_path is not None else (BUILD_DIR / f"inspect_{src.stem}.png")
    dest.parent.mkdir(parents=True, exist_ok=True)
    effective_max_res = (
        max_resolution if max_resolution is not None
        else ((PREVIEW_PNG_WIDTH, PREVIEW_PNG_HEIGHT) if _is_repo_shot_images_path(dest) else None)
    )

    if src.suffix.lower() in {".png", ".jpg", ".jpeg", ".webp"}:
        if effective_max_res is not None:
            _atomic_save_png_resized(src, dest, effective_max_res)
        else:
            atomic_copy_file(src, dest)
    else:
        _extract_video_frame_png(src, dest, kind, value, effective_max_res, timeout=timeout, frame_spec=frame_spec)

    with safe_open_image(dest) as im:
        width, height = im.size
    report: dict[str, Any] = {
        "source": str(src), "frame_spec": frame_spec, "frame_path": str(dest),
        "width": width, "height": height, "overlay_path": None, "visual_diff": None,
    }
    if visual_diff_baseline is not None:
        base_p = Path(visual_diff_baseline)
        if not base_p.is_file():
            raise FileNotFoundError(f"Visual diff baseline not found: {base_p}")
        report["visual_diff"] = _compute_visual_diff(dest, base_p, dest.with_name(f"{dest.stem}_diff.png"))
    if layout_overlay:
        overlay_out = dest.with_name(f"{dest.stem}_overlay.png")
        _apply_layout_overlay(dest, overlay_out)
        report["overlay_path"] = str(overlay_out)
    return report


def clip_filename_for_shot(source_file: str | Path, scene_name: str) -> str:
    """Return deterministic `<chapter>_<SceneName>.png` filename (e.g. `ch01_S01Hook.png`)."""
    stem = Path(source_file).stem
    m = re.match(r"shots(\d+)", stem, flags=re.IGNORECASE)
    chapter_tag = f"ch{int(m.group(1)):02d}" if m else stem
    clean_scene = str(scene_name).strip()
    if clean_scene.lower().startswith(f"{chapter_tag.lower()}_"):
        return f"{clean_scene}.png"
    return f"{chapter_tag}_{clean_scene}.png"


def discover_episode_clip_targets(
    *,
    repo_root: str | Path = REPO_ROOT,
    episode: str | Path | None = None,
    chapter: int | None = None,
    shots: Sequence[str] | None = None,
) -> list[tuple[str, str, str]]:
    """Discover every declared Manim shot `Scene` subclass across `shots*.py` in deterministic order.

    Returns a list of `(rel_source_file, scene_name, clip_filename)` tuples.
    """
    root = Path(repo_root)
    by_name, by_file = discover_shot_classes(repo_root=root, episode=episode)

    explicit = parse_shot_list(shots)
    if explicit:
        targets: list[tuple[str, str, str]] = []
        missing: list[str] = []
        for sname in explicit:
            if sname not in by_name:
                missing.append(sname)
                continue
            rel_fname = by_name[sname][0]
            targets.append((rel_fname, sname, clip_filename_for_shot(rel_fname, sname)))
        if missing:
            raise ValueError(f"Unknown shot class(es) for --export-clips: {', '.join(missing)}")
        return targets

    chapter_prefix = f"shots{int(chapter):02d}" if chapter is not None else None
    targets = []
    for rel_fname in sorted(by_file.keys()):
        if chapter_prefix is not None and not Path(rel_fname).stem.lower().startswith(chapter_prefix):
            continue
        for cls_name, _start_ln, _end_ln in by_file[rel_fname]:
            targets.append((rel_fname, cls_name, clip_filename_for_shot(rel_fname, cls_name)))
    return targets


def _is_exact_hd_png(path: Path, expected_size: tuple[int, int] = (PREVIEW_PNG_WIDTH, PREVIEW_PNG_HEIGHT)) -> bool:
    """Return True if `path` is a valid PNG with exact `expected_size` `(1280, 720)`."""
    if not path.is_file() or path.stat().st_size < 24:
        return False
    try:
        with safe_open_image(path, apply_exif_transpose=False) as im:
            return im.size == (int(expected_size[0]), int(expected_size[1]))
    except Exception:
        return False


def _clip_source_digest(
    chapter_path: Path,
    repo_root: Path,
    *,
    hash_context: ChapterHashContext | None = None,
    shared_visual_digest: bytes | None = None,
) -> str:
    """Return a deterministic SHA-256 hex digest of `chapter_path`, episode/chapter helpers,
    shared `components/*.py`, visual assets (`brand`, `emblems`, `people`, `products`, `fonts`,
    `icons`), and `assets/media_manifest.json` using cached/scoped shared asset digests."""
    root = Path(repo_root)
    h = hashlib.sha256()

    def _hash_file(p: Path, label: str) -> None:
        if p.is_file():
            h.update(label.encode("utf-8"))
            h.update(b"\x00")
            st = p.stat()
            h.update(_digest_file_stat_cached(p, st.st_size, st.st_mtime_ns))
            h.update(b"\x00")

    _hash_file(chapter_path, chapter_path.name)
    ep_dir = chapter_path.parent.parent
    for ep_dep in (chapter_path.parent / "_helpers.py", ep_dir / "episode_config.py", ep_dir / "episode_facts.py",):
        try:
            rel_lbl = ep_dep.relative_to(root).as_posix()
        except ValueError:
            rel_lbl = ep_dep.name
        _hash_file(ep_dep, rel_lbl)
    comp_dir = root / "components"
    if comp_dir.is_dir():
        for cf in sorted(comp_dir.glob("*.py")):
            _hash_file(cf, cf.name)
    if shared_visual_digest is not None:
        vis_digest = shared_visual_digest
    elif hash_context is not None and hash_context.visual_assets_digest is not None:
        vis_digest = hash_context.visual_assets_digest
    else:
        vis_digest = _shared_visual_assets_digest(root, episode_dir=ep_dir)
    h.update(b"visual_assets_digest\x00")
    h.update(vis_digest)
    h.update(b"\x00")
    _hash_file(root / "assets" / "media_manifest.json", "assets/media_manifest.json")
    return h.hexdigest()


def _atomic_save_exact_hd_png(
    src: Path,
    dest: Path,
    target_size: tuple[int, int] = (PREVIEW_PNG_WIDTH, PREVIEW_PNG_HEIGHT),
    *,
    metadata: dict[str, str] | None = None,
) -> Path:
    """Atomically save `src` to `dest` guaranteed to be exact `(1280, 720)` PNG with sRGB cICP."""
    from PIL import Image, ImageOps, PngImagePlugin

    tw, th = int(target_size[0]), int(target_size[1])
    with safe_open_image(src) as im:
        if im.size == (tw, th) and src.suffix.lower() == ".png" and not metadata:
            return _bv_write_cicp_png_copy(src, dest)
        fitted = (
            im.copy()
            if im.size == (tw, th)
            else ImageOps.fit(im.convert("RGBA"), (tw, th), Image.Resampling.LANCZOS)
        )
        pnginfo = None
        if metadata:
            pnginfo = PngImagePlugin.PngInfo()
            for k, v in sorted(metadata.items()):
                pnginfo.add_text(str(k), str(v))
        buf = io.BytesIO()
        save_kw: dict[str, Any] = {"format": "PNG", "optimize": True}
        if pnginfo is not None:
            save_kw["pnginfo"] = pnginfo
        fitted.save(buf, **save_kw)
    tagged = inject_png_cicp_bytes(buf.getvalue(), PNG_CICP_SRGB_PAYLOAD)
    return atomic_write_bytes(dest, tagged)


def _bv_build_clip_render_env(root: Path, ep_dir: Path, plate_resolution: str) -> dict[str, str]:
    base_env = dict(os.environ)
    extra_py_paths = [str(root), str(ep_dir)]
    if base_env.get("PYTHONPATH"):
        extra_py_paths.append(base_env["PYTHONPATH"])
    base_env["PYTHONPATH"] = os.pathsep.join(extra_py_paths)
    if plate_resolution and not base_env.get("MANIM_PLATE_RESOLUTION"):
        base_env["MANIM_PLATE_RESOLUTION"] = str(plate_resolution)
    return base_env


def export_episode_clips(
    *,
    episode: str | Path | None = None,
    out_dir: str | Path | None = None,
    chapter: int | None = None,
    shots: Sequence[str] | None = None,
    workers: int = 1,
    resume: bool = False,
    resolution: str = PREVIEW_PNG_MANIM_RES,
    plate_resolution: str = "720p",
    timeout: float = DEFAULT_SHOT_RENDER_TIMEOUT,
    repo_root: str | Path = REPO_ROOT,
    media_dir: str | Path | None = None,
) -> dict[str, Any]:
    """Render Manim shot scenes at exact HD (`1280x720`) PNG into `videos/<video-name>/clips/`."""
    _bv_validate_workers(workers)
    root = Path(repo_root)
    ep_slug = _episode_slug(episode, repo_root=root)
    dest_dir = Path(out_dir) if out_dir is not None else resolve_episode_clips_dir(episode, repo_root=root)
    dest_dir.mkdir(parents=True, exist_ok=True)
    targets = discover_episode_clip_targets(repo_root=root, episode=episode, chapter=chapter, shots=shots)
    if not targets:
        return {"episode": ep_slug, "clips_dir": str(dest_dir), "resolution": PREVIEW_PNG_RESOLUTION, "total": 0, "exported": [], "skipped": [], "files": []}

    ep_dir = resolve_episode_dir(episode, repo_root=root)
    base_env = _bv_build_clip_render_env(root, ep_dir, plate_resolution)
    skipped_set: set[str] = set()
    pending_by_file: dict[Path, list[tuple[str, Path]]] = {}
    target_dests: list[tuple[str, Path]] = []
    for rel_fname, cls_name, out_name in targets:
        dest = dest_dir / out_name
        target_dests.append((cls_name, dest))
        if resume and _is_exact_hd_png(dest):
            skipped_set.add(cls_name)
            continue
        src_path = Path(rel_fname)
        pending_by_file.setdefault(src_path if src_path.is_absolute() else (root / src_path), []).append((cls_name, dest))

    shared_visual_digest = _shared_visual_assets_digest(root, episode_dir=ep_dir)

    def _export_chapter_batch(batch: tuple[Path, list[tuple[str, Path]]]) -> list[tuple[str, Path]]:
        src_path, shot_items = batch

        def _render_into(m_dir: Path) -> list[tuple[str, Path]]:
            cmd = _bv_manim_still_cmd(src_path, *(c for c, _ in shot_items), resolution=resolution, media_dir=m_dir)
            run_subprocess(cmd, cwd=str(root), env=base_env, check=True, capture_output=False, on_error="raise", timeout=timeout)
            src_digest = _clip_source_digest(src_path, root, shared_visual_digest=shared_visual_digest)
            return [
                (
                    cls_name,
                    _atomic_save_exact_hd_png(
                        _bv_latest_png(m_dir, cls_name, f"Clip PNG not found for {cls_name} in {m_dir}"),
                        dest, metadata={"source_digest": src_digest},
                    ),
                )
                for cls_name, dest in shot_items
            ]

        if media_dir is not None and workers == 1:
            return _render_into(Path(media_dir))
        with tempfile.TemporaryDirectory(prefix=f"manim_clip_{src_path.stem}_") as tmp_dir:
            return _render_into(Path(tmp_dir))

    chapter_batches = list(pending_by_file.items())
    if chapter_batches:
        _run_batch_parallel(chapter_batches, _export_chapter_batch, workers=workers, key_fn=lambda item: item[0].stem)

    exported = [c for c, _ in target_dests if c not in skipped_set]
    skipped = [c for c, _ in target_dests if c in skipped_set]
    return {
        "episode": ep_slug, "clips_dir": str(dest_dir), "resolution": PREVIEW_PNG_RESOLUTION,
        "total": len(targets), "exported": exported, "skipped": skipped, "files": [str(d) for _, d in target_dests],
    }


def render_smoke_stills(
    out_dir: str | Path | None = None,
    shots=None,
    modified_only=True,
    base_ref=None,
    timeout=DEFAULT_SHOT_RENDER_TIMEOUT,
    workers: int = 1,
    media_dir: str | Path | None = None,
    episode: str | Path | None = None,
):
    """Render fast HD (1280x720) smoke-test stills into a unique isolated output directory.

    By default (`out_dir=None`), allocates a unique temp directory (`manim_smoke_*`) instead
    of writing to bare `/tmp`, and renders each target in an isolated `--media_dir` so
    concurrent runs never clobber each other.
    """
    _bv_validate_workers(workers)
    out_path = Path(out_dir) if out_dir is not None else Path(tempfile.mkdtemp(prefix="manim_smoke_"))
    out_path.mkdir(parents=True, exist_ok=True)
    targets = resolve_smoke_targets(shots=shots, modified_only=modified_only, base_ref=base_ref, episode=episode)
    if not targets:
        print("[build_video] No modified shots detected; skipping untouched smoke renders.")
        return []

    # Group targets by chapter module while preserving first-seen chapter order
    chapter_groups: dict[str, list[tuple[str, str, str]]] = {}
    for target in targets:
        chapter_groups.setdefault(target[0], []).append(target)
    grouped_items = list(chapter_groups.items())

    def _render_chapter_group(group: tuple[str, list[tuple[str, str, str]]]) -> dict[str, Path]:
        fname, ch_targets = group
        cls_names = [cls_name for _, cls_name, _ in ch_targets]
        chapter_tag = Path(fname).stem

        def _invoke_and_collect(m_dir: Path) -> dict[str, Path]:
            cmd = _bv_manim_still_cmd(REPO_ROOT / fname, *cls_names, resolution=PREVIEW_PNG_MANIM_RES, media_dir=m_dir)
            run_subprocess(cmd, cwd=str(REPO_ROOT), check=True, capture_output=False, on_error="raise", timeout=timeout)
            return {
                cls_name: atomic_copy_file(
                    _bv_latest_png(m_dir, cls_name, f"Smoke PNG not found for {cls_name}"),
                    out_path / out_name,
                )
                for _, cls_name, out_name in ch_targets
            }

        if media_dir is not None:
            return _invoke_and_collect(Path(media_dir))
        with tempfile.TemporaryDirectory(prefix=f"manim_smoke_{chapter_tag}_") as tmp_dir:
            return _invoke_and_collect(Path(tmp_dir))

    group_results = _run_batch_parallel(grouped_items, _render_chapter_group, workers=workers, key_fn=lambda g: g[0])
    rendered_by_cls: dict[str, Path] = {}
    for res_map in group_results:
        rendered_by_cls.update(res_map)
    return [rendered_by_cls[cls_name] for _, cls_name, _ in targets]


# ---------------------------------------------------------------------------
# Delivery Packaging & Localization Wiring (Main 16:9 Video Only)
# ---------------------------------------------------------------------------

def build_localization_cmd(
    *,
    repo_root: str | Path = REPO_ROOT,
    episode: str | Path | None = None,
    export_en_captions: bool = True,
    validate_kit: bool = True,
    validate_mla: bool = True,
    verify_master_video: str | Path | None = None,
    c2pa_policy: str | None = None,
) -> list[str]:
    """Construct the `pipeline/localization_and_publish.py` invocation command."""
    root = Path(repo_root)
    script = root / "pipeline" / "localization_and_publish.py"
    cmd = [sys.executable, str(script)]
    if export_en_captions:
        cmd.append("--export-en-captions")
    if validate_kit:
        cmd.append("--validate-kit")
    if validate_mla:
        cmd.append("--validate-mla")
    if verify_master_video is not None:
        cmd.extend(["--verify-master", str(verify_master_video)])
    if c2pa_policy is not None:
        norm_c2pa_policy = c2pa_policy.strip().lower() if isinstance(c2pa_policy, str) else ""
        if norm_c2pa_policy not in VALID_C2PA_POLICIES:
            raise ValueError(f"Unsupported C2PA policy {c2pa_policy!r} " f"(expected one of: {', '.join(VALID_C2PA_POLICIES)}).")
        cmd.extend(["--c2pa-policy", norm_c2pa_policy])
    if episode is not None and not _is_default_episode(episode, repo_root=root):
        slug = _episode_slug(episode, repo_root=root)
        ep_dist = _episode_dist_dir(episode, repo_root=root)
        cmd.extend([
            "--episode", slug,
            "--ar-srt", str(ep_dist / "captions" / "captions.ar.srt"),
            "--ar-vtt", str(ep_dist / "captions" / "captions.ar.vtt"),
            "--ar-ttml", str(ep_dist / "captions" / "captions.ar.ttml"),
            "--en-srt", str(ep_dist / "captions" / "captions.en.srt"),
            "--en-vtt", str(ep_dist / "captions" / "captions.en.vtt"),
            "--en-ttml", str(ep_dist / "captions" / "captions.en.ttml"),
            "--manifest", str(ep_dist / "localization_manifest.json"),
            "--metadata-seo", str(ep_dist / "metadata_seo.md"),
            "--cadence-json", str(ep_dist / "analytics_cadence.json"),
            "--engagement-md", str(ep_dist / "engagement_kit.md"),
        ])
    return cmd


def run_localization_and_publish(
    *,
    repo_root: str | Path = REPO_ROOT,
    episode: str | Path | None = None,
    export_en_captions: bool = True,
    validate_kit: bool = True,
    validate_mla: bool = True,
    verify_master_video: str | Path | None = None,
    c2pa_policy: str | None = None,
    timeout: float = DEFAULT_PACKAGE_TIMEOUT,
) -> bool:
    """Run `pipeline/localization_and_publish.py` if present, enforcing explicit `timeout=`."""
    root = Path(repo_root)
    script = root / "pipeline" / "localization_and_publish.py"
    if not script.is_file():
        return False
    cmd = build_localization_cmd(
        repo_root=root,
        episode=episode,
        export_en_captions=export_en_captions,
        validate_kit=validate_kit,
        validate_mla=validate_mla,
        verify_master_video=verify_master_video,
        c2pa_policy=c2pa_policy,
    )
    if len(cmd) == 2:
        return False
    print(f"[build_video] running localization/publish: {' '.join(cmd)}")
    run_subprocess(cmd, cwd=str(root), check=True, capture_output=False, on_error="raise", timeout=timeout)
    return True


def _load_profile_mix_sounds(
    explicit_timeline: str | Path | None,
    merged_tl: dict[str, Any] | None,
) -> list[dict[str, Any]]:
    """Resolve SFX cue list for `--master --voice --profile` audio mixing.

    Honors an explicit `--timeline` path (raising on missing or malformed timeline JSON)
    instead of silently ignoring it in favor of the auto-merged chapter timeline.
    """
    if explicit_timeline is not None:
        tl_path = Path(explicit_timeline)
        if not tl_path.is_file():
            raise FileNotFoundError(f"Explicit SFX timeline not found: {tl_path}")
        try:
            payload = json.loads(tl_path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            raise ValueError(f"Malformed SFX timeline JSON ({tl_path}): {exc}") from exc
        if isinstance(payload, dict) and isinstance(payload.get("sounds"), list):
            return list(payload["sounds"])
        if isinstance(payload, list):
            return list(payload)
        raise ValueError(f"SFX timeline must contain a 'sounds' list: {tl_path}")
    if isinstance(merged_tl, dict) and isinstance(merged_tl.get("sounds"), list):
        return list(merged_tl["sounds"])
    return []


CANONICAL_TWO_COVER_FILENAMES: tuple[str, ...] = ("youtube_4k.png", "facebook_1080p.png",)


def _canonical_master_filenames(episode_slug: str) -> tuple[str, ...]:
    """Return canonical 16:9 long-form master filenames in deterministic order (never Shorts)."""
    return (f"{episode_slug}_youtube_8k60.mp4", f"{episode_slug}_facebook_1080p60.mp4", f"{episode_slug}_master.mp4",)


def _normalize_video_paths(raw_videos: str | Path | Sequence[str | Path] | None) -> list[Path]:
    """Normalize a scalar or sequence of video paths into a deduplicated list preserving order."""
    if raw_videos is None:
        return []
    items: Sequence[str | Path] = (raw_videos,) if isinstance(raw_videos, (str, Path)) else raw_videos
    out: list[Path] = []
    seen: set[Path] = set()
    for item in items:
        if item is None:
            continue
        text = str(item).strip()
        if not text:
            continue
        p = Path(text)
        key = p.resolve()
        if key not in seen:
            seen.add(key)
            out.append(p)
    return out


def _resolve_cli_videos(raw_video: str | Sequence[str] | None) -> list[str]:
    """Return deduplicated CLI ``--video`` paths as strings preserving first-seen order."""
    return [str(p) for p in _normalize_video_paths(raw_video)]


def _resolve_single_cli_video(
    args: argparse.Namespace,
    parser: argparse.ArgumentParser,
    *,
    stage_flag: str,
) -> str | None:
    """Resolve at most one ``--video`` path for non-packaging stages; reject multiple flags."""
    videos = _resolve_cli_videos(getattr(args, "video", None))
    if len(videos) > 1:
        parser.error(
            f"{stage_flag} accepts at most one --video path (got {len(videos)}: {', '.join(videos)}). "
            "Pass multiple --video flags only with --package."
        )
    return videos[0] if videos else None


def discover_default_package_files(
    *,
    repo_root: str | Path = REPO_ROOT,
    episode: str | Path | None = None,
    extra_files: Sequence[str | Path] | None = None,
) -> list[Path]:
    """Collect complete main 16:9 release bundle artifacts: canonical 16:9 long-form masters
    (YouTube 8K60, Facebook 1080p60, main master — never Shorts), captions (AR+EN), metadata,
    strict two-cover thumbnails (`youtube_4k.png` + `facebook_1080p.png` only) + manifest,
    dubbing stems, and optional extra files."""
    root = Path(repo_root)
    dist_dir = _episode_dist_dir(episode, repo_root=root)
    ep_slug = _episode_slug(episode, repo_root=root)
    reserved_names = {"checksums.sha256", "manifest.json"}
    candidates: list[Path] = []
    seen_resolved: set[Path] = set()

    def _add_candidate(fp: Path, *, allow_manifest_name: bool = False) -> None:
        if not fp.is_file():
            return
        if not allow_manifest_name and fp.name in reserved_names:
            return
        res = fp.resolve()
        if res not in seen_resolved:
            seen_resolved.add(res)
            candidates.append(fp)

    for master_name in _canonical_master_filenames(ep_slug):
        _add_candidate(dist_dir / master_name)

    for rel in (
        "captions/captions.ar.srt",
        "captions/captions.ar.vtt",
        "captions/captions.ar.ttml",
        "captions/captions.en.srt",
        "captions/captions.en.vtt",
        "captions/captions.en.ttml",
        "metadata_seo.md",
        "localization_manifest.json",
        "analytics_cadence.json",
        "engagement_kit.md",
    ):
        _add_candidate(dist_dir / rel)
    # Enforce strict two-cover rule: bundle ONLY youtube_4k.png + facebook_1080p.png (+ manifest.json).
    thumbs_dir = dist_dir / "thumbnails"
    if thumbs_dir.is_dir():
        for cover_name in CANONICAL_TWO_COVER_FILENAMES:
            _add_candidate(thumbs_dir / cover_name)
        _add_candidate(thumbs_dir / "manifest.json", allow_manifest_name=True)
    # Include dubbing stems from canonical videos/<episode>/dubbing_stems/
    for stems_dir in (dist_dir / "dubbing_stems", dist_dir / "stems"):
        if stems_dir.is_dir():
            for stem_file in sorted(list(stems_dir.glob("*.wav")) + [stems_dir / "stems_manifest.json"]):
                _add_candidate(stem_file)
    for f in extra_files or ():
        _add_candidate(Path(f))
    return candidates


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
    validate_mla: bool = True,
    verify_master_video: str | Path | Sequence[str | Path] | None = None,
    allow_missing_masters: bool = False,
    repo_root: str | Path = REPO_ROOT,
    episode: str | Path | None = None,
    timeout: float = DEFAULT_PACKAGE_TIMEOUT,
) -> Path:
    """Wire localization/publish verification (if present) + `package_delivery.py` bundling
    with chapters, metadata, sources, thumbnails, captions, and dubbing stems."""
    root = Path(repo_root)
    ep_dist_dir = _episode_dist_dir(episode, repo_root=root)
    explicit_masters = _normalize_video_paths(verify_master_video)
    if run_localization:
        run_localization_and_publish(
            repo_root=root, episode=episode, export_en_captions=True, validate_kit=True,
            validate_mla=validate_mla, verify_master_video=explicit_masters[0] if explicit_masters else None, timeout=timeout,
        )
        for extra_master in explicit_masters[1:]:
            run_localization_and_publish(
                repo_root=root, episode=episode, export_en_captions=False, validate_kit=False,
                validate_mla=False, verify_master_video=extra_master, timeout=timeout,
            )

    explicit_files = files is not None and len(files) > 0
    package_files = (
        [Path(f) for f in files] if explicit_files
        else discover_default_package_files(repo_root=root, episode=episode, extra_files=explicit_masters or None)
    )
    if not package_files:
        raise ValueError("No deliverable files found to package")

    resolved_chapters = Path(chapters) if chapters is not None else None
    resolved_metadata = Path(metadata) if metadata is not None else None
    resolved_sources = Path(sources) if sources is not None else None
    if not explicit_files:
        default_meta, default_loc = ep_dist_dir / "metadata_seo.md", ep_dist_dir / "localization_manifest.json"
        ep_sources = resolve_episode_dir(episode, repo_root=root) / "sources.json"
        default_sources = ep_sources if ep_sources.is_file() else (root / "plan" / "sources.json")
        if resolved_chapters is None:
            resolved_chapters = default_meta if default_meta.is_file() else (default_loc if default_loc.is_file() else None)
        if resolved_metadata is None and default_meta.is_file():
            resolved_metadata = default_meta
        if resolved_sources is None and default_sources.is_file():
            resolved_sources = default_sources

    excluded_names = {p.name for p in (resolved_metadata, resolved_sources) if p is not None}
    filtered_files = [fp for fp in package_files if fp.name not in excluded_names]
    pkg_kwargs: dict[str, Any] = {
        "out_dir": out_dir, "files": filtered_files or package_files, "qc_json": qc_json, "meta": meta, "timeout": timeout,
    }
    pkg_sig = inspect.signature(audio_master.package_release)
    has_var_kw = any(p.kind == inspect.Parameter.VAR_KEYWORD for p in pkg_sig.parameters.values())
    for k, val in (("chapters", resolved_chapters), ("metadata", resolved_metadata), ("sources", resolved_sources), ("allow_missing_masters", allow_missing_masters or None)):
        if val is not None and (k in pkg_sig.parameters or has_var_kw):
            pkg_kwargs[k] = val
    return audio_master.package_release(**pkg_kwargs)


def _build_cli_parser() -> argparse.ArgumentParser:
    """Construct the CLI argument parser for ``pipeline/build_video.py``."""
    parser = argparse.ArgumentParser(description="Build & assemble the Manim video pipeline.")
    parser.add_argument("--episode", default=None, help=f"Episode slug under videos/ or explicit path (default: {DEFAULT_EPISODE_SLUG}).")
    parser.add_argument("--preflight", action="store_true", help="Run environment, font, WCAG, script & asset preflight.")
    parser.add_argument("--preflight-json", action="store_true", help="Emit preflight report as JSON.")
    parser.add_argument("--skip-preflight", action="store_true", help="Skip automatic preflight before full builds.")
    parser.add_argument("--captions", action="store_true", help="Generate Arabic SRT/WebVTT captions.")
    parser.add_argument("--align", metavar="WORDS_JSON", help="Align Iraqi voiceover word timestamps -> build/ledger.json + chapter cues.")
    parser.add_argument("--alignment", metavar="MANIFEST_JSON", help="Pass verified alignment manifest JSON to chapter renders.")
    parser.add_argument("--audio-duration", type=float, help="Optional audio duration (seconds) for --align.")
    parser.add_argument("--sfx-timeline", action="store_true", help="Merge real per-chapter SFX timelines into build/sfx.timeline.json.")
    parser.add_argument("--finalize", action="store_true", help="Loudness-normalize & mux voiceover + SFX onto rendered video.")
    parser.add_argument("--dubbing-stems", "--export-stems", dest="export_stems", action="store_true", help="Export 48 kHz 24-bit stereo WAV dubbing stems (dialogue, SFX, M&E).")
    parser.add_argument("--stems-dir", help="Output directory for --dubbing-stems/--export-stems (defaults to --out or videos/<episode>/dubbing_stems).")
    parser.add_argument(
        "--video",
        action="append",
        default=None,
        help=(
            "Input video for --finalize, --dubbing-stems reference, --profile, --frame, "
            "or repeatable master video(s) for --localize/--package."
        ),
    )
    parser.add_argument("--voice", help="Input Iraqi voiceover WAV/M4A/PCM for --finalize or --dubbing-stems/--export-stems.")
    parser.add_argument("--voice-pcm", action="store_true", help="Treat --voice input as raw Gemini 3.8 Flash TTS 24 kHz 16-bit mono PCM (.pcm/.raw).")
    parser.add_argument("--tts-mastering", action="store_true", help="Apply Gemini 3.8 Flash TTS broadcast voice mastering chain (48 kHz soxr, EQ, deesser, dynamics, 2-pass -14 LUFS).")
    parser.add_argument("--music", help="Optional music bed for --finalize or --dubbing-stems/--export-stems (auto-ducked under voice).")
    parser.add_argument("--timeline", help="Optional SFX timeline JSON for --finalize or --dubbing-stems/--export-stems.")
    parser.add_argument("--standard", choices=["youtube", "ebu", "atsc"], default="youtube", help="Loudness target.")
    parser.add_argument("--codec", choices=["h264", "hevc", "prores"], default="hevc", help="Master codec (hevc H.265 Main BT.709 SDR, h264 BT.709 SDR, or prores 422 HQ mezzanine).")
    parser.add_argument(
        "--profile",
        choices=(*audio_master.EXPORT_PROFILES.keys(), *audio_master.EXPORT_PROFILE_ALIASES.keys()),
        default=None,
        help="Canonical main 16:9 SDR ITU-R BT.709 export profile (youtube-8k60 [HEVC Main] or facebook-1080p60 [H.264 High@L4.2]).",
    )
    parser.add_argument("--two-pass", action="store_true", help="Enable true 2-pass Constrained VBR encoding for --profile or --finalize exports.")
    parser.add_argument(
        "--lossless-intermediates",
        action=argparse.BooleanOptionalAction,
        default=True,
        help="Render chapter intermediates in lossless format (default: enabled; pass --no-lossless-intermediates to disable).",
    )
    parser.add_argument("--keep-intermediates", action="store_true", help="Keep temporary lossless mezzanine / audio mix intermediates.")
    parser.add_argument("--mezzanine-codec", choices=list(audio_master.MEZZANINE_CODECS), default="ffv1", help="Lossless mezzanine codec.")
    parser.add_argument("--out", help="Output path for --finalize, --profile, --dubbing-stems, --frame, or --package.")
    parser.add_argument("--localize", action="store_true", help="Run pipeline/localization_and_publish.py.")
    parser.add_argument("--package", action="store_true", help="Bundle final deliverables via package_delivery.py.")
    parser.add_argument("--package-out", help="Explicit output directory for --package (avoids colliding with --out on chained video exports).")
    parser.add_argument("--package-files", nargs="+", help="Explicit file list to bundle with --package.")
    parser.add_argument(
        "--allow-missing-masters",
        action="store_true",
        help="Allow --package to bundle metadata/captions without any rendered video master.",
    )
    parser.add_argument("--chapters", help="Optional chapters source for --package.")
    parser.add_argument("--metadata", help="Optional metadata file for --package.")
    parser.add_argument("--sources", help="Optional sources JSON (e.g. plan/sources.json) for --package.")
    parser.add_argument("--qc-json", help="Optional qc.json path to embed in --package manifest.")
    parser.add_argument("--smoke", action="store_true", help="Render smoke-test PNG stills to a unique temp directory.")
    parser.add_argument("--export-clips", action="store_true", help="Render every shot Scene at exact HD (1280x720) PNG into clips/.")
    parser.add_argument("--shots", action="append", help="Render ONLY specified shot class(es) (comma-separated or repeated).")
    parser.add_argument("--section", help="Render targeted section or shot group (e.g. S01Hook, ch01).")
    parser.add_argument("--modified-only", action="store_true", help="Render ONLY shots modified in git diff.")
    parser.add_argument("--all-smoke", action="store_true", help="Render all default smoke stills even if unmodified.")
    parser.add_argument("--base-ref", help="Optional git ref (e.g. HEAD, origin/main, HEAD~1) for modified-shot detection.")
    parser.add_argument("--draft", action="store_true", help="Render fast 480p15 draft preview.")
    parser.add_argument("--watch", action="store_true", help="Poll watched .py files and hot re-render on save.")
    parser.add_argument("--watch-interval", type=float, default=0.5, help="Polling interval in seconds for --watch (default: 0.5).")
    parser.add_argument("--frame", help="Extract exact frame index (N) or timestamp (e.g. 2.5s / 00:02.5) from --video.")
    parser.add_argument("--layout-overlay", action="store_true", help="Draw 16:9 SMPTE 80%% safe-zone overlays onto --frame output.")
    parser.add_argument("--visual-diff", "--diff", dest="visual_diff", metavar="BASELINE_PNG", help="Compute visual diff against BASELINE_PNG.")
    parser.add_argument("--diff-threshold", "--visual-diff-threshold", dest="diff_threshold", type=float, default=None, help="Fail if MAE exceeds threshold.")
    parser.add_argument("--dry-run", action="store_true", help="Print planned pipeline actions as JSON without invoking Manim or FFmpeg.")
    parser.add_argument("--log-level", default="INFO", choices=("DEBUG", "INFO", "WARNING", "ERROR"), help="Logging verbosity level.")
    parser.add_argument("--preview", action="store_true", help="Render 720p30 preview video.")
    parser.add_argument("--master", action="store_true", help="Render 4K60 (or 8K60 with --master-resolution 8k) master video.")
    parser.add_argument("--8k", dest="render_8k", action="store_true", help="Render native 8K60 (7680x4320 @ 60fps) master video.")
    parser.add_argument("--master-resolution", choices=("4k", "8k"), default="4k", help="Target resolution for --master renders.")
    parser.add_argument("--chapter", type=int, help="Render only this chapter number.")
    parser.add_argument("--workers", type=int, default=1, help="Parallel worker count (default: 1).")
    parser.add_argument("--resume", action="store_true", help="Skip already-rendered chapters whose content hash matches.")
    return parser


def _resolve_requested_mode(args: argparse.Namespace) -> str | None:
    if args.render_8k or (args.master and args.master_resolution == "8k"):
        return "8k"
    if args.master:
        return "master"
    if args.draft:
        return "draft"
    if args.preview or args.watch:
        return "preview"
    return None


def _bv_add_profile_to_dry_run_plan(
    args: argparse.Namespace,
    parser: argparse.ArgumentParser,
    ctx: dict[str, Any],
    dry_mode: str | None,
    plan: dict[str, Any],
) -> None:
    try:
        profile_spec = audio_master.get_export_profile(args.profile)
    except ValueError as exc:
        parser.error(str(exc))
    single_video = _resolve_single_cli_video(args, parser, stage_flag="--profile")
    if (args.master or args.render_8k) and not single_video:
        planned_src = resolve_mezzanine_path(
            ctx["ep_build_dir"], ctx["ep_stem"],
            mode="8k" if dry_mode == "8k" else "master", mezzanine_codec=args.mezzanine_codec,
        )
        plan["skip_lossy_finalize"] = True
        plan["cleanup_intermediates"] = not bool(args.keep_intermediates)
    else:
        planned_src = Path(single_video) if single_video else (ctx["ep_dist_dir"] / f"{ctx['ep_stem']}_master.mp4")
        if args.finalize:
            plan["skip_lossy_finalize"] = True
            plan["single_pass_finalize_profile"] = True
    planned_out = Path(args.out) if args.out else (ctx["ep_dist_dir"] / str(profile_spec["default_filename"]))
    plan.update({"export_profile": profile_spec, "export_source": str(planned_src), "export_out": str(planned_out)})
    if args.two_pass:
        pass_stem = "x265_2pass" if str(profile_spec.get("video_codec") or "").lower() == "libx265" else "x264_2pass"
        with tempfile.TemporaryDirectory(prefix=f"ffmpeg_2pass_{args.profile}_") as pass_dir:
            p1, p2 = audio_master.build_export_profile_two_pass_cmds(
                planned_src, planned_out, args.profile, passlogfile=Path(pass_dir) / pass_stem, audio_path=args.voice,
            )
        plan["export_cmds"], plan["export_cmd"] = [p1, p2], p2
    else:
        plan["export_cmd"] = audio_master.build_export_profile_cmd(planned_src, planned_out, args.profile, audio_path=args.voice)


def _handle_dry_run(args: argparse.Namespace, parser: argparse.ArgumentParser, ctx: dict[str, Any]) -> None:
    dry_mode = _resolve_requested_mode(args)
    planned_shots = parse_shot_list(args.shots)
    if not planned_shots and args.section:
        planned_shots = resolve_section_targets(args.section, repo_root=REPO_ROOT, episode=args.episode)
        if not planned_shots:
            parser.error(f"--section {args.section!r} matched no shot classes")
    elif not planned_shots and args.modified_only:
        planned_shots = [cls_name for _, cls_name in detect_modified_shots(base_ref=args.base_ref, repo_root=REPO_ROOT, episode=args.episode)]

    planned_chapters: list[int] = []
    render_commands: list[list[str]] = []
    eff_mode = dry_mode or "preview"
    if planned_shots:
        by_name, _ = discover_shot_classes(repo_root=REPO_ROOT, episode=args.episode)
        render_commands = [
            _bv_manim_cmd(eff_mode, REPO_ROOT / by_name[sname][0], sname, save_sections=bool(args.section))
            for sname in planned_shots if sname in by_name
        ]
    elif args.chapter is not None or (dry_mode is not None and not args.modified_only):
        selected_chapters = [c for c in ctx["ep_chapters"] if c[0] == args.chapter] if args.chapter is not None else ctx["ep_chapters"]
        planned_chapters = [int(args.chapter)] if args.chapter is not None else [num for num, *_ in selected_chapters]
        render_commands = [
            _bv_manim_cmd(eff_mode, REPO_ROOT / fname, cls_name, lossless=bool(args.lossless_intermediates))
            for _num, fname, cls_name, _title in selected_chapters
        ]

    plan: dict[str, Any] = {
        "dry_run": True, "episode": ctx["ep_slug"], "episode_dir": str(ctx["episode_dir"]),
        "log_level": args.log_level, "mode": dry_mode,
        "plate_resolution": _plate_resolution_for_mode(eff_mode, profile=args.profile),
        "profile": args.profile, "two_pass": bool(args.two_pass), "tts_mastering": bool(args.tts_mastering),
        "voice_pcm": bool(args.voice_pcm), "watch": bool(args.watch), "chapter": args.chapter,
        "chapters": planned_chapters, "section": args.section, "modified_only": bool(args.modified_only),
        "shots": planned_shots, "render_commands": render_commands, "workers": args.workers,
        "stems_dir": args.stems_dir or str(ctx["ep_dist_dir"] / "dubbing_stems"),
        "package": bool(args.package), "frame": args.frame, "visual_diff": args.visual_diff, "diff_threshold": args.diff_threshold,
    }
    if args.export_clips:
        clip_dir = Path(args.out) if args.out else resolve_episode_clips_dir(args.episode, repo_root=REPO_ROOT)
        clip_targets = discover_episode_clip_targets(repo_root=REPO_ROOT, episode=args.episode, chapter=args.chapter, shots=args.shots)
        plan.update({
            "export_clips": True, "clips_dir": str(clip_dir), "clips_resolution": PREVIEW_PNG_RESOLUTION,
            "clip_count": len(clip_targets),
            "clips_targets": [{"source": r, "scene": c, "filename": o} for r, c, o in clip_targets],
        })
        if dry_mode is None or not render_commands:
            plan["render_commands"] = [_bv_manim_still_cmd(REPO_ROOT / r, c, resolution=PREVIEW_PNG_MANIM_RES) for r, c, _ in clip_targets]
    if args.smoke:
        smoke_targets = resolve_smoke_targets(
            shots=args.shots, modified_only=bool(args.modified_only), all_smoke=bool(args.all_smoke),
            base_ref=args.base_ref, repo_root=REPO_ROOT, episode=args.episode,
        )
        plan.update({"smoke": True, "smoke_targets": [{"source": r, "scene": c, "png": p} for r, c, p in smoke_targets]})
        if dry_mode is None or not render_commands:
            plan["render_commands"] = [_bv_manim_still_cmd(REPO_ROOT / r, c, low_quality=True) for r, c, _ in smoke_targets]
    if args.profile:
        _bv_add_profile_to_dry_run_plan(args, parser, ctx, dry_mode, plan)
    print(json.dumps(plan, ensure_ascii=False, indent=2))


def _handle_prep_stages(args: argparse.Namespace, _parser: argparse.ArgumentParser, ctx: dict[str, Any]) -> None:
    if args.preflight or args.preflight_json:
        report = run_preflight(episode=args.episode)
        print(json.dumps(report, ensure_ascii=False, indent=2) if args.preflight_json else format_preflight_report(report))
        if report["status"] != "PASS":
            sys.exit(1)
    if args.captions:
        ep_script = discover_episode_script(ctx["episode_dir"], repo_root=REPO_ROOT)
        ep_cuts = extract_episode_shot_cuts(ctx["ep_slug"], repo_root=REPO_ROOT) or None
        srt, vtt, n_cues, problems = generate_captions(
            script_path=ep_script,
            out_dir=ctx["ep_dist_dir"] / "captions",
            episode=ctx["ep_slug"],
            shot_cuts=ep_cuts,
        )
        ttml = srt.with_suffix(".ttml")
        en_srt = srt.with_name("captions.en.srt")
        en_suffix = " + EN bilingual tracks" if en_srt.is_file() else ""
        print(f"[build_video] captions: {n_cues} cues -> {srt.name}, {vtt.name}, {ttml.name}{en_suffix} (violations={len(problems)})")
        if problems:
            for idx, msg in problems[:10]:
                print(f"  cue {idx}: {msg}")
            sys.exit(1)
    if args.align:
        manifest, manifest_path, out_ledger = build_chapter_alignment_manifest(
            args.align, audio_duration=args.audio_duration, episode=args.episode,
        )
        print(f"[build_video] aligned {len(manifest['chapters'])} chapters ({ctx['ep_slug']}) -> {manifest_path.name}, {out_ledger.name}")
    if args.sfx_timeline:
        payload, out_tl = build_master_sfx_timeline(episode=args.episode)
        print(f"[build_video] sfx timeline (merged real chapters): {len(payload['sounds'])} cues -> {out_tl}")
    if args.smoke:
        smoke_kwargs: dict[str, Any] = {"shots": args.shots, "modified_only": not args.all_smoke, "base_ref": args.base_ref}
        smoke_sig = inspect.signature(render_smoke_stills).parameters
        if "workers" in smoke_sig:
            smoke_kwargs["workers"] = args.workers
        if args.episode is not None and "episode" in smoke_sig:
            smoke_kwargs["episode"] = args.episode
        paths = render_smoke_stills(**smoke_kwargs)
        if paths:
            print(f"[build_video] smoke stills: {', '.join(str(p) for p in paths)}")
    if args.export_clips:
        clip_summary = export_episode_clips(
            episode=args.episode, out_dir=args.out, chapter=args.chapter,
            shots=args.shots, workers=args.workers, resume=args.resume,
        )
        print(
            f"[build_video] exported HD ({clip_summary['resolution']}) clips -> {clip_summary['clips_dir']} "
            f"(exported={len(clip_summary['exported'])}, skipped={len(clip_summary['skipped'])}, total={clip_summary['total']})"
        )


def resolve_mezzanine_path(
    ep_build_dir: Path | str,
    ep_stem: str,
    *,
    mode: str = "master",
    mezzanine_codec: str = "ffv1",
) -> Path:
    """Return resolution-tagged lossless mezzanine path (`*_4k` vs `*_8k`) so 4K and 8K builds never collide."""
    mode_norm = str(mode or "master").strip().lower()
    res_tag = "8k" if mode_norm in ("8k", "8k60", "youtube-8k60", "master-8k") else "4k"
    ext = ".mov" if mezzanine_codec == "prores" else ".mkv"
    return Path(ep_build_dir) / f"{ep_stem}_master_mezzanine_{res_tag}{ext}"


def _prepare_profile_audio_mix(
    args: argparse.Namespace, ctx: dict[str, Any], ref_video: Path, timeline_src: Any, merged_tl: dict | None, suffix: str,
) -> Path:
    out_audio = Path(args.voice)
    ctx["profile_audio_is_mixed_wav"] = False
    profile_sounds = _load_profile_mix_sounds(timeline_src, merged_tl)
    if args.music or profile_sounds:
        tmp_mix_wav = ctx["ep_build_dir"] / f".{ref_video.stem}_{suffix}.wav"
        tmp_mix_wav.parent.mkdir(parents=True, exist_ok=True)
        try:
            dur = audio_master.probe_media_duration(ref_video)
            eff_music_db, _, _ = audio_master.resolve_music_headroom_db(
                requested_music_db=getattr(args, "music_db", None),
                has_sfx=(bool(args.music) and bool(profile_sounds)),
                tension_events=profile_sounds if args.music else None,
            )
            voice_align_db = audio_master.probe_voice_alignment_gain_db(
                args.voice,
                target_lufs=float(audio_master.LOUDNESS_TARGETS["youtube"]["lufs"]),
                tts_mastering=bool(args.tts_mastering),
                voice_pcm=bool(args.voice_pcm),
                timeout=DEFAULT_FFMPEG_TIMEOUT,
            )
            mix_cmd = audio_master.build_dynamic_ducked_mix_cmd(
                args.voice, tmp_mix_wav, duration=dur, music_path=args.music, sounds=profile_sounds,
                music_db=eff_music_db,
                voice_align_db=voice_align_db,
                voice_pcm=bool(args.voice_pcm),
                tts_mastering=bool(args.tts_mastering),
            )
            with audio_master.ffmpeg_filter_script_cmd(mix_cmd) as exec_cmd:
                run_subprocess(exec_cmd, cwd=str(REPO_ROOT), check=True, capture_output=False, on_error="raise", timeout=DEFAULT_FFMPEG_TIMEOUT)
        except Exception:
            tmp_mix_wav.unlink(missing_ok=True)
            raise
        out_audio = tmp_mix_wav
        ctx["profile_audio_is_mixed_wav"] = True
        if not args.keep_intermediates:
            ctx["temp_intermediates"].append(tmp_mix_wav)
    return out_audio


def _bv_assemble_full_episode_render(args: argparse.Namespace, ctx: dict[str, Any], mode: str, vids: list[Path]) -> None:
    _, mode_fps = _manim_quality_spec(mode)
    if mode not in ("master", "8k"):
        out = ctx["ep_dist_dir"] / f"{ctx['ep_stem']}_{mode}.mp4"
        concat_chapters_crossfade(vids, out, mezzanine=False, fps=mode_fps)
        ctx["produced_video"] = out
        print(f"[build_video] assembled {len(ctx['ep_chapters'])} chapters ({mode}): {out}")
        return
    mezz_out = resolve_mezzanine_path(ctx["ep_build_dir"], ctx["ep_stem"], mode=mode, mezzanine_codec=args.mezzanine_codec)
    concat_chapters_crossfade(vids, mezz_out, mezzanine=True, mezzanine_codec=args.mezzanine_codec, fps=mode_fps)
    merged_tl, merged_tl_path = build_master_sfx_timeline(chapter_videos=vids, episode=args.episode)
    print(f"[build_video] assembled lossless mezzanine ({args.mezzanine_codec}): {mezz_out} (sfx={len(merged_tl['sounds'])} cues -> {merged_tl_path.name})")
    ctx["produced_video"] = mezz_out
    if args.voice and args.profile:
        if not args.keep_intermediates:
            ctx["temp_intermediates"].append(mezz_out)
        if args.export_stems:
            audio_master.export_dubbing_stems(
                args.voice, args.stems_dir or str(ctx["ep_dist_dir"] / "dubbing_stems"),
                timeline_path=args.timeline or merged_tl_path, music_path=args.music, reference_media=mezz_out,
                standard=args.standard, voice_pcm=bool(args.voice_pcm), tts_mastering=bool(args.tts_mastering),
            )
        ctx["profile_audio_override"] = _prepare_profile_audio_mix(args, ctx, mezz_out, args.timeline, merged_tl, "profile_mix")
        print(f"[build_video] routing lossless mezzanine directly to --profile {args.profile} (avoiding double lossy H.264 re-encoding)")
    elif args.voice:
        final_out = Path(args.out) if args.out else (ctx["ep_dist_dir"] / f"{ctx['ep_stem']}_master.mp4")
        if args.out:
            ctx["out_used_by_video_stage"] = True
        audio_master.finalize_master(
            mezz_out, args.voice, final_out, timeline_path=args.timeline or merged_tl_path,
            music_path=args.music, standard=args.standard, codec=args.codec,
            export_stems_dir=args.stems_dir if args.export_stems else None,
            voice_pcm=bool(args.voice_pcm), tts_mastering=bool(args.tts_mastering), two_pass=bool(args.two_pass),
        )
        ctx["produced_video"], ctx["produced_has_audio"] = final_out, True
        print(f"[build_video] finalized master ({args.standard}/{args.codec}): {final_out}")


def _handle_render_stages(args: argparse.Namespace, parser: argparse.ArgumentParser, ctx: dict[str, Any]) -> None:
    mode = _resolve_requested_mode(args)
    if mode is None:
        return
    explicit_shots = parse_shot_list(args.shots)
    if not explicit_shots and args.section:
        explicit_shots = resolve_section_targets(args.section, repo_root=REPO_ROOT, episode=args.episode)
        if not explicit_shots:
            parser.error(f"--section {args.section!r} matched no shot classes")

    def _execute_render_pass(*, override_shots: Sequence[str] | None = None, override_chapters: Sequence[int] | None = None) -> None:
        target_shots = list(override_shots) if override_shots is not None else explicit_shots
        if target_shots:
            vids = render_shots_parallel(target_shots, mode=mode, section=args.section, workers=args.workers, episode=args.episode)
            print(f"[build_video] rendered shots ({mode}): {', '.join(str(v) for v in vids)}")
        elif override_chapters is not None:
            vids = render_chapters_parallel(
                list(override_chapters), mode=mode, workers=args.workers, resume=args.resume,
                alignment_path=args.alignment, episode=args.episode, lossless=bool(args.lossless_intermediates),
            )
            print(f"[build_video] rendered changed chapter(s) {list(override_chapters)} ({mode}): {', '.join(str(v) for v in vids)}")
        elif args.modified_only:
            mod_shots = detect_modified_shots(base_ref=args.base_ref, episode=args.episode)
            if not mod_shots:
                print(f"[build_video] No modified shots detected; skipping untouched {mode} renders.")
            else:
                vids = render_shots_parallel([cls for _, cls in mod_shots], mode=mode, workers=args.workers, episode=args.episode)
                print(f"[build_video] rendered modified shots ({mode}): {', '.join(str(v) for v in vids)}")
        elif args.chapter:
            vp = render_chapter(
                args.chapter, mode=mode, resume=args.resume, alignment_path=args.alignment,
                episode=args.episode, lossless=bool(args.lossless_intermediates),
            )
            print(f"[build_video] rendered chapter {args.chapter} ({mode}): {vp}")
        else:
            if not args.skip_preflight:
                ensure_preflight(episode=args.episode)
            if not ctx["ep_chapters"]:
                raise ValueError(f"No chapter driver files found for episode {ctx['ep_slug']!r} in {ctx['episode_dir']}")
            vids = render_chapters_parallel(
                [num for num, *_ in ctx["ep_chapters"]], mode=mode, workers=args.workers, resume=args.resume,
                alignment_path=args.alignment, episode=args.episode, lossless=bool(args.lossless_intermediates),
            )
            _bv_assemble_full_episode_render(args, ctx, mode, vids)

    if not args.watch:
        _execute_render_pass()
        return

    watch_err_path = ctx["ep_build_dir"] / "last_error.json"
    try:
        _execute_render_pass()
    except Exception as exc:
        save_error_state(exc, stage="watch_initial_render", state_path=watch_err_path)
        print(f"[build_video] initial watch render failed ({type(exc).__name__}: {exc}); entering watch loop...")
    else:
        clear_error_state(watch_err_path)
    watch_targets = resolve_watch_targets(repo_root=REPO_ROOT, episode=args.episode, chapter=args.chapter, explicit_shots=explicit_shots)

    def _on_watch_change(changed: list[Path]) -> None:
        inc = resolve_incremental_watch_targets(changed, repo_root=REPO_ROOT, episode=args.episode, chapter=args.chapter, explicit_shots=explicit_shots)
        if inc["scope"] == "shots":
            _execute_render_pass(override_shots=inc["shots"])
        elif inc["scope"] == "chapters":
            _execute_render_pass(override_chapters=inc["chapters"])
        elif inc["scope"] == "mixed":
            if inc["shots"]:
                _execute_render_pass(override_shots=inc["shots"])
            if inc["chapters"]:
                _execute_render_pass(override_chapters=inc["chapters"])
        else:
            _execute_render_pass()

    print(f"[build_video] watch mode active ({len(watch_targets)} targets, interval={args.watch_interval}s)")
    watch_and_rerender(watch_targets, _on_watch_change, poll_interval=args.watch_interval, error_state_path=watch_err_path)


def _handle_frame_stage(args: argparse.Namespace, parser: argparse.ArgumentParser, ctx: dict[str, Any]) -> None:
    if args.frame is None:
        return
    video_path = _resolve_single_cli_video(args, parser, stage_flag="--frame")
    if not video_path:
        parser.error("--frame requires --video (or image path via --video)")
    frame_out = args.out if args.out is not None else (ctx["ep_build_dir"] / f"inspect_{Path(video_path).stem}.png")
    insp = inspect_frame(
        video_path, args.frame, out_path=frame_out,
        layout_overlay=args.layout_overlay, visual_diff_baseline=args.visual_diff,
    )
    if args.diff_threshold is not None and insp.get("visual_diff") is not None:
        passed, actual_mae = check_visual_diff_threshold(insp["visual_diff"], threshold=args.diff_threshold, metric="mae")
        insp["visual_diff"]["threshold"] = float(args.diff_threshold)
        insp["visual_diff"]["gate_passed"] = passed
        print(json.dumps(insp, ensure_ascii=False, indent=2))
        if not passed:
            save_error_state(
                f"Visual diff gate failed: mae={actual_mae:.4f} > threshold={args.diff_threshold:.4f}",
                stage="visual_diff_gate", state_path=ctx["ep_build_dir"] / "last_error.json",
            )
            sys.exit(1)
    else:
        print(json.dumps(insp, ensure_ascii=False, indent=2))


def _handle_finalize_and_stems(args: argparse.Namespace, parser: argparse.ArgumentParser, ctx: dict[str, Any]) -> None:
    if args.finalize:
        video_path = _resolve_single_cli_video(args, parser, stage_flag="--finalize")
        if not video_path or not args.voice or (not args.out and not args.profile):
            parser.error("--finalize requires --video, --voice, and --out (or --profile)")
        stems_target = (args.stems_dir or str(ctx["ep_dist_dir"] / "dubbing_stems")) if args.export_stems else None
        resolved_tl = args.timeline or audio_master.discover_sfx_timeline(ctx["ep_build_dir"])
        if args.profile:
            src_vid = Path(video_path)
            if stems_target:
                audio_master.export_dubbing_stems(
                    args.voice, stems_target, timeline_path=resolved_tl,
                    music_path=args.music, reference_media=src_vid, standard=args.standard,
                    voice_pcm=bool(args.voice_pcm),
                    tts_mastering=bool(args.tts_mastering),
                )
            ctx["profile_audio_override"] = _prepare_profile_audio_mix(args, ctx, src_vid, resolved_tl, None, "finalize_profile_mix")
            ctx["produced_video"] = src_vid
            ctx["produced_has_audio"] = False
            print(f"[build_video] routing --finalize directly into --profile {args.profile} (single video encode pass)")
        else:
            if args.out:
                ctx["out_used_by_video_stage"] = True
            out = audio_master.finalize_master(
                video_path, args.voice, args.out, timeline_path=resolved_tl, music_path=args.music,
                standard=args.standard, codec=args.codec, export_stems_dir=stems_target, tension_ducking=True,
                voice_pcm=bool(args.voice_pcm),
                tts_mastering=bool(args.tts_mastering),
                two_pass=bool(args.two_pass),
            )
            ctx["produced_video"] = out
            ctx["produced_has_audio"] = True
            print(f"[build_video] finalized ({args.standard}/{args.codec}): {out}")
    elif args.export_stems and not ((args.master or args.render_8k) and args.voice):
        ref_video = _resolve_single_cli_video(args, parser, stage_flag="--dubbing-stems")
        if not args.voice:
            parser.error("--dubbing-stems/--export-stems requires --voice")
        stems_target = args.stems_dir or args.out or str(ctx["ep_dist_dir"] / "dubbing_stems")
        resolved_tl = args.timeline or audio_master.discover_sfx_timeline(ctx["ep_build_dir"])
        stem_res = audio_master.export_dubbing_stems(
            args.voice, stems_target, timeline_path=resolved_tl, music_path=args.music,
            reference_media=ref_video, duration=args.audio_duration, standard=args.standard,
            voice_pcm=bool(args.voice_pcm),
            tts_mastering=bool(args.tts_mastering),
        )
        print(f"[build_video] exported dubbing stems -> {stem_res['out_dir']} ({stem_res['manifest_path'].name})")


def _handle_profile_export(args: argparse.Namespace, parser: argparse.ArgumentParser, ctx: dict[str, Any]) -> None:
    if not args.profile:
        return
    try:
        profile_spec = audio_master.get_export_profile(args.profile)
    except ValueError as exc:
        parser.error(str(exc))
    single_video = _resolve_single_cli_video(args, parser, stage_flag="--profile")
    default_master = ctx["ep_dist_dir"] / f"{ctx['ep_stem']}_master.mp4"
    if ctx["produced_video"] is not None:
        src_video = ctx["produced_video"]
    elif single_video:
        src_video = Path(single_video)
    elif default_master.is_file():
        src_video = default_master
    else:
        parser.error("--profile requires --video (or --master / an existing master video)")
    export_out = Path(args.out) if args.out else (ctx["ep_dist_dir"] / str(profile_spec["default_filename"]))
    if args.out:
        ctx["out_used_by_video_stage"] = True
    resolved_audio = (
        None
        if ctx["produced_has_audio"]
        else (ctx["profile_audio_override"] if ctx["profile_audio_override"] is not None else args.voice)
    )
    export_kwargs: dict[str, Any] = {"audio_path": resolved_audio}
    is_mixed_wav = bool(ctx.get("profile_audio_is_mixed_wav"))
    if args.two_pass:
        export_kwargs["two_pass"] = True
    # Only apply voice-bus TTS mastering during profile export if audio was NOT already mixed with music/SFX
    if args.tts_mastering and not is_mixed_wav:
        export_kwargs["tts_mastering"] = True
    if not is_mixed_wav and resolved_audio is not None:
        is_mixed_wav = audio_master.is_riff_wav_file(Path(resolved_audio))
    if args.voice_pcm and not is_mixed_wav:
        export_kwargs["voice_pcm"] = True
    try:
        exported = audio_master.export_for_profile(src_video, export_out, args.profile, **export_kwargs)
    finally:
        for tmp_path in ctx["temp_intermediates"]:
            try:
                if tmp_path.exists():
                    tmp_path.unlink()
            except OSError:
                pass
    ctx["produced_video"] = exported
    ctx["produced_has_audio"] = True
    print(f"[build_video] exported profile ({args.profile}): {exported}")


def _handle_publish_stages(args: argparse.Namespace, _parser: argparse.ArgumentParser, ctx: dict[str, Any]) -> None:
    verify_videos = (
        [str(ctx["produced_video"])]
        if ctx.get("produced_video") is not None
        else _resolve_cli_videos(getattr(args, "video", None))
    )
    if args.localize:
        ran = run_localization_and_publish(
            episode=args.episode,
            export_en_captions=True,
            validate_kit=True,
            verify_master_video=verify_videos[0] if verify_videos else None,
        )
        for extra_video in verify_videos[1:]:
            run_localization_and_publish(
                episode=args.episode,
                export_en_captions=False,
                validate_kit=False,
                validate_mla=False,
                verify_master_video=extra_video,
            )
        print(f"[build_video] localization/publish: {'completed' if ran else 'skipped (script not present)'}")
    if args.package:
        out_used_by_video = bool(
            ctx.get("out_used_by_video_stage")
            or getattr(args, "profile", None)
            or getattr(args, "finalize", False)
            or getattr(args, "frame", None) is not None
            or getattr(args, "export_stems", False)
            or ((getattr(args, "master", False) or getattr(args, "render_8k", False)) and getattr(args, "voice", None))
        )
        pkg_out = (
            getattr(args, "package_out", None)
            or (args.out if (args.out and not out_used_by_video) else None)
            or str(ctx["ep_dist_dir"] / "release_package")
        )
        pkg_master_arg: str | list[str] | None = (
            verify_videos if len(verify_videos) > 1 else (verify_videos[0] if verify_videos else None)
        )
        packaged = run_delivery_packaging(
            pkg_out,
            files=args.package_files,
            chapters=args.chapters,
            metadata=args.metadata,
            sources=args.sources,
            qc_json=args.qc_json,
            run_localization=not args.localize,
            verify_master_video=pkg_master_arg,
            allow_missing_masters=bool(getattr(args, "allow_missing_masters", False)),
            episode=args.episode,
        )
        print(f"[build_video] packaged deliverables -> {packaged}")


_STAGE_DISPATCH: tuple[tuple[str, Any], ...] = (
    ("prep", _handle_prep_stages),
    ("render", _handle_render_stages),
    ("frame", _handle_frame_stage),
    ("finalize", _handle_finalize_and_stems),
    ("profile", _handle_profile_export),
    ("publish", _handle_publish_stages),
)


def main(argv: list[str] | None = None):
    parser = _build_cli_parser()
    args = parser.parse_args(argv)
    logging.basicConfig(level=getattr(logging, args.log_level, logging.INFO), format="[%(levelname)s] %(message)s")

    has_action = any([
        args.dry_run, args.preflight, args.preflight_json, args.captions, bool(args.align),
        args.sfx_timeline, args.smoke, args.export_clips, args.preview, args.master,
        args.render_8k, args.draft, args.watch, args.frame is not None, args.finalize,
        args.export_stems, bool(args.profile), args.localize, args.package,
    ])
    if not has_action:
        parser.print_help()
        return

    episode_dir = resolve_episode_dir(args.episode, repo_root=REPO_ROOT)
    ctx: dict[str, Any] = {
        "episode_dir": episode_dir,
        "ep_slug": _episode_slug(args.episode, repo_root=REPO_ROOT),
        "ep_build_dir": _episode_build_dir(args.episode, repo_root=REPO_ROOT),
        "ep_dist_dir": _episode_dist_dir(args.episode, repo_root=REPO_ROOT),
        "ep_stem": _episode_output_stem(args.episode, repo_root=REPO_ROOT),
        "ep_chapters": discover_episode_chapters(episode_dir, repo_root=REPO_ROOT),
        "produced_video": None,
        "produced_has_audio": False,
        "profile_audio_override": None,
        "temp_intermediates": [],
    }
    if args.dry_run:
        _handle_dry_run(args, parser, ctx)
        return
    for _stage_name, handler in _STAGE_DISPATCH:
        handler(args, parser, ctx)


if __name__ == "__main__":
    main()
