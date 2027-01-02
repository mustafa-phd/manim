"""Canonical AST-based shot class discovery shared by ``pipeline.build_video`` and ``pipeline.media_selector``.

Zero ``sys.path`` mutations and zero eager ``manim`` imports.
"""
from __future__ import annotations

import ast
import importlib
import json
import re
import site
import threading
from pathlib import Path
from typing import Any

if __package__ in (None, ""):
    site.addsitedir(str(Path(__file__).resolve().parent.parent))

from pipeline.common import bootstrap_cli_package as _bootstrap_cli_package, parse_ast_cached, read_json_file
from pipeline.episode import (
    DEFAULT_EPISODE_SLUG,
    REPO_ROOT,
    is_default_episode,
    load_episode_plugin,
    resolve_episode_build_dir,
    resolve_episode_dir,
)

_bootstrap_cli_package(__package__, __file__)

_SHOT_AST_CACHE_LOCK = threading.Lock()
_SHOT_AST_CACHE: dict[
    tuple[str, tuple[tuple[str, int, int], ...]], tuple[dict[str, tuple[str, int, int]], dict[str, list[tuple[str, int, int]]]],
] = {}


def is_scene_class(node: ast.AST) -> bool:
    """Return True if an AST ClassDef inherits from a Manim Scene/ThreeDScene base."""
    if not isinstance(node, ast.ClassDef):
        return False
    for base in node.bases:
        if isinstance(base, ast.Name) and "Scene" in base.id:
            return True
        if isinstance(base, ast.Attribute) and "Scene" in base.attr:
            return True
    return False


def iter_episode_shot_files(
    repo_root: str | Path = REPO_ROOT,
    episode: str | Path | None = None,
) -> list[Path]:
    """Return deduplicated, sorted ``shots*.py`` files for ``episode``."""
    root = Path(repo_root)
    ep_dir = resolve_episode_dir(episode, repo_root=root)
    ep_chapters = ep_dir / "chapters"
    if is_default_episode(episode, repo_root=root):
        raw_candidates = (
            sorted(list(ep_chapters.glob("shots*.py")) if ep_chapters.is_dir() else [])
            + sorted(list((root / "chapters").glob("shots*.py")) if (root / "chapters").is_dir() else [])
            + sorted(root.glob("shots*.py"))
        )
    else:
        raw_candidates = (
            sorted(list(ep_chapters.glob("shots*.py")) if ep_chapters.is_dir() else [])
            + sorted(list(ep_dir.glob("shots*.py")) if ep_dir.is_dir() else [])
        )
    seen_paths: set[Path] = set()
    shot_candidates: list[Path] = []
    for cand in raw_candidates:
        if cand not in seen_paths:
            seen_paths.add(cand)
            shot_candidates.append(cand)
    return shot_candidates


def discover_shot_classes(
    repo_root: str | Path = REPO_ROOT,
    episode: str | Path | None = None,
) -> tuple[dict[str, tuple[str, int, int]], dict[str, list[tuple[str, int, int]]]]:
    """Parse all ``shots*.py`` files via AST and index Scene subclasses by name and file.

    Results are cached per ``(resolved_root, episode_dir, file_stat_signature)`` so repeated
    calls across 14 chapters parse each ``shots*.py`` file once instead of 14 times.

    Returns:
        ``(by_name, by_file)`` where:
          ``by_name``: ``{cls_name: (rel_fname, start_line, end_line)}``
          ``by_file``: ``{rel_fname: [(cls_name, start_line, end_line), ...]}``
    """
    root = Path(repo_root)
    ep_dir = resolve_episode_dir(episode, repo_root=root)
    shot_candidates = iter_episode_shot_files(repo_root=root, episode=episode)

    stat_sig_list: list[tuple[str, int, int]] = []
    for p in shot_candidates:
        try:
            st = p.stat()
            stat_sig_list.append((str(p), st.st_mtime_ns, st.st_size))
        except OSError:
            stat_sig_list.append((str(p), -1, -1))
    cache_key = (f"{root.resolve()}|{ep_dir.resolve()}", tuple(stat_sig_list))

    with _SHOT_AST_CACHE_LOCK:
        cached = _SHOT_AST_CACHE.get(cache_key)
    if cached is not None:
        cached_by_name, cached_by_file = cached
        return dict(cached_by_name), {k: list(v) for k, v in cached_by_file.items()}

    by_name: dict[str, tuple[str, int, int]] = {}
    by_file: dict[str, list[tuple[str, int, int]]] = {}
    for p in shot_candidates:
        try:
            rel_name = p.relative_to(root).as_posix()
        except ValueError:
            rel_name = p.name
        try:
            tree = parse_ast_cached(p, filename=str(p))
        except (OSError, SyntaxError):
            continue
        entries: list[tuple[str, int, int]] = []
        for node in tree.body:
            if not is_scene_class(node):
                continue
            start_ln = int(getattr(node, "lineno", 1))
            end_ln = int(getattr(node, "end_lineno", start_ln))
            entries.append((node.name, start_ln, end_ln))
            if node.name not in by_name:
                by_name[node.name] = (rel_name, start_ln, end_ln)
        if entries:
            by_file[rel_name] = entries

    with _SHOT_AST_CACHE_LOCK:
        _SHOT_AST_CACHE[cache_key] = (dict(by_name), {k: list(v) for k, v in by_file.items()},)
    return by_name, by_file


def discover_episode_chapters(
    episode_dir: str | Path | None = None,
    *,
    repo_root: str | Path = REPO_ROOT,
) -> list[tuple[int, str, str, str]]:
    """Return ordered ``(chapter_num, rel_anim_path, scene_class, title)`` tuples for an episode."""
    root = Path(repo_root)
    ep_dir = Path(episode_dir) if episode_dir is not None else resolve_episode_dir(repo_root=root)
    try:
        is_def = ep_dir.resolve() == resolve_episode_dir(DEFAULT_EPISODE_SLUG, repo_root=root).resolve()
    except (OSError, ValueError):
        is_def = False
    if is_def:
        plugin = load_episode_plugin(DEFAULT_EPISODE_SLUG, repo_root=root, required=False)
        if plugin is not None and plugin.chapters:
            return plugin.chapter_tuples(f"videos/{DEFAULT_EPISODE_SLUG}")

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


def extract_chapter_word_cues(
    anim_path: Path,
    ch_num: int | None = None,
    class_name: str | None = None,
) -> list[Any]:
    """Extract chapter word cues (``CH{ch_num:02d}_WORD_CUES`` or ``WORD_CUES``) without importing Manim."""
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


def _resolve_chapter_timeline_offsets(
    ep_chapters,
    ep_dir: Path,
    bdir: Path,
    chapter_local_max: dict[int, float],
    total_duration_s: float | None,
) -> dict[int, tuple[float, float]]:
    offsets: dict[int, tuple[float, float]] = {}
    align_path = bdir / "chapter_alignment.json"
    if align_path.is_file():
        try:
            align_data = read_json_file(align_path)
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
            seg_data = read_json_file(ep_dir / "script_segments.json")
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


_BIDI_AND_DIACRITIC_RE = re.compile(r"[\u200e\u200f\u202a-\u202e\u2066-\u2069\ufeff\u064b-\u065f\u0670]")
_SRT_RANGE_RE = re.compile(
    r"^(\d{2}):(\d{2}):(\d{2})[,.](\d{3})\s*-->\s*(\d{2}):(\d{2}):(\d{2})[,.](\d{3})"
)


def _normalize_cue_phrase(text: str) -> str:
    """Strip BiDi control marks and Arabic diacritics and collapse whitespace for cue matching."""
    return " ".join(_BIDI_AND_DIACRITIC_RE.sub("", text).split())


def _resolve_closing_shot_cut_from_captions(
    ep_dir: Path,
    closing_phrase: str,
    t0: float,
    t1: float,
) -> tuple[float | None, float | None]:
    """Match the closing shot's first spoken cue phrase against ``captions/captions.ar.srt``.

    Returns ``(matched_start_s, track_end_s)`` where ``matched_start_s`` is anchored to the
    exact spoken cue start inside the closing chapter (e.g. ``1763.086`` for ``s124.end_bridge``).
    """
    norm_phrase = _normalize_cue_phrase(closing_phrase)
    srt_path = ep_dir / "captions" / "captions.ar.srt"
    if not norm_phrase or not srt_path.is_file():
        return None, None
    try:
        raw = srt_path.read_text(encoding="utf-8")
    except OSError:
        return None, None

    cues: list[tuple[float, float, str]] = []
    for block in re.split(r"\r?\n\s*\r?\n", raw.strip()):
        lines = [ln.strip() for ln in block.splitlines() if ln.strip()]
        if len(lines) < 2:
            continue
        ts_idx = 1 if _SRT_RANGE_RE.match(lines[1]) else (0 if _SRT_RANGE_RE.match(lines[0]) else -1)
        if ts_idx < 0:
            continue
        m = _SRT_RANGE_RE.match(lines[ts_idx])
        if not m:
            continue
        start_s = int(m.group(1)) * 3600 + int(m.group(2)) * 60 + int(m.group(3)) + int(m.group(4)) / 1000.0
        end_s = int(m.group(5)) * 3600 + int(m.group(6)) * 60 + int(m.group(7)) + int(m.group(8)) / 1000.0
        body = _normalize_cue_phrase(" ".join(lines[ts_idx + 1 :]))
        cues.append((round(start_s, 3), round(end_s, 3), body))

    if not cues:
        return None, None
    track_end_s = cues[-1][1]
    effective_end = max(t1, track_end_s)
    for start_s, _end_s, body in reversed(cues):
        if norm_phrase in body and t0 + 1e-3 < start_s < effective_end - 1e-3:
            return start_s, track_end_s
    return None, track_end_s


def extract_episode_shot_cuts(
    episode: str | Path | None = None,
    *,
    repo_root: str | Path = REPO_ROOT,
    total_duration_s: float | None = None,
) -> list[float]:
    """Deterministically extract global shot-cut timestamps from chapter drivers and episode timeline."""
    root = Path(repo_root)
    ep_dir = resolve_episode_dir(episode, repo_root=root)
    ep_chapters = discover_episode_chapters(ep_dir, repo_root=root)
    if not ep_chapters:
        return []
    bdir = resolve_episode_build_dir(episode, repo_root=root)

    last_ch_num = ep_chapters[-1][0]
    chapter_plates: dict[int, list[float]] = {}
    chapter_local_max: dict[int, float] = {}
    chapter_raw_max: dict[int, float] = {}
    closing_shot_phrase = ""
    for ch_num, fname, cls_name, _title in ep_chapters:
        drv_path = (root / fname) if (root / fname).is_file() else (ep_dir / fname)
        plates: list[float] = []
        max_t, prev_shot_id = 0.0, ""
        for item in extract_chapter_word_cues(drv_path, ch_num=ch_num, class_name=cls_name):
            if not isinstance(item, (list, tuple)) or len(item) < 3:
                continue
            key, phrase, t_val = str(item[0]), str(item[1]), float(item[2])
            max_t = max(max_t, t_val)
            shot_id = key.split(":", 1)[0] if ":" in key else key.split(".", 1)[0]
            if (key.endswith(".plate") or (prev_shot_id and shot_id != prev_shot_id)) and t_val > 0.0:
                plates.append(t_val)
                if ch_num == last_ch_num:
                    closing_shot_phrase = phrase
            prev_shot_id = shot_id
        chapter_plates[ch_num] = sorted(set(plates))
        chapter_raw_max[ch_num] = max(max_t, 1.0)
        chapter_local_max[ch_num] = max(max_t + 2.0, 1.0)

    offsets = _resolve_chapter_timeline_offsets(ep_chapters, ep_dir, bdir, chapter_local_max, total_duration_s)
    cuts: set[float] = set()
    for ch_num, _f, _c, _t in ep_chapters:
        t0, t1 = offsets.get(ch_num, (0.0, 0.0))
        if t0 > 0.0:
            cuts.add(round(t0, 3))
        local_span, ch_dur = chapter_local_max.get(ch_num, 1.0), max(0.0, t1 - t0)
        ratio = (ch_dur / local_span) if (local_span > 0 and ch_dur > 0) else 1.0
        pts = chapter_plates.get(ch_num, ())
        for idx, pt in enumerate(pts):
            is_closing_cut = ch_num == last_ch_num and idx == len(pts) - 1
            if is_closing_cut:
                anchored_t, srt_end_s = _resolve_closing_shot_cut_from_captions(
                    ep_dir, closing_shot_phrase, t0, t1,
                )
                if anchored_t is not None:
                    cuts.add(round(anchored_t, 3))
                    continue
                unpadded_span = chapter_raw_max.get(ch_num, 1.0)
                unpadded_ratio = (ch_dur / unpadded_span) if (unpadded_span > 0 and ch_dur > 0) else 1.0
                eff_end = max(t1, srt_end_s or 0.0)
                g_t = t0 + pt * unpadded_ratio
                if t0 + 1e-3 < g_t < eff_end - 1e-3:
                    cuts.add(round(g_t, 3))
                continue
            g_t = t0 + pt * ratio
            if t0 + 1e-3 < g_t < t1 - 1e-3:
                cuts.add(round(g_t, 3))
    return sorted(cuts)
