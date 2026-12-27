"""Canonical AST-based shot class discovery shared by ``pipeline.build_video`` and ``pipeline.media_selector``.

Zero ``sys.path`` mutations and zero eager ``manim`` imports.
"""
from __future__ import annotations

import ast
import threading
from pathlib import Path

try:
    from pipeline.episode import REPO_ROOT, is_default_episode, resolve_episode_dir
except ImportError:
    from episode import REPO_ROOT, is_default_episode, resolve_episode_dir

_SHOT_AST_CACHE_LOCK = threading.Lock()
_SHOT_AST_CACHE: dict[
    tuple[str, tuple[tuple[str, int, int], ...]],
    tuple[dict[str, tuple[str, int, int]], dict[str, list[tuple[str, int, int]]]],
] = {}


def clear_shot_ast_cache() -> None:
    """Clear the stat-keyed AST shot discovery cache (useful in tests)."""
    with _SHOT_AST_CACHE_LOCK:
        _SHOT_AST_CACHE.clear()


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
            tree = ast.parse(p.read_text(encoding="utf-8"), filename=str(p))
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
        _SHOT_AST_CACHE[cache_key] = (
            dict(by_name),
            {k: list(v) for k, v in by_file.items()},
        )
    return by_name, by_file
