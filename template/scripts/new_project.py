#!/usr/bin/env python3
"""One-command episode scaffolder for the Manim studio template.

Usage:
    python template/scripts/new_project.py <dest_dir> [--title "عنوان الحلقة"] [--name episode01] [--force]

Creates a self-contained, ready-to-render episode workspace from ``template/`` with:
  - Path-traversal & self-overwrite protection
  - Strict Noto Kufi Arabic typography (zero fallback)
  - Single canonical references/ layout (zero duplicate reference copies)
  - Clean starter structure (brand/, scripts/, src/, data/, references/, audio/, dist/, qc/)
"""
from __future__ import annotations

import argparse
import re
import shutil
import sys
from pathlib import Path

TEMPLATE_ROOT = Path(__file__).resolve().parent.parent

_CANONICAL_FILES = (
    "Makefile",
    "README.md",
    "arabic_text.py",
    ".gitignore",
)
_CANONICAL_DIRS = (
    "brand",
    "scripts",
    "src",
    "data",
    "references",
)
_EMPTY_WORK_DIRS = (
    "chapters",
    "audio",
    "dist",
    "qc",
)
_SLUG_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]{0,63}$")
_IGNORED_NAMES = frozenset({"__pycache__", ".DS_Store", ".pytest_cache"})


def _validate_dest(dest_dir: str | Path, base_dir: str | Path | None, template_root: Path) -> Path:
    """Validate destination path against NUL bytes, traversal escapes, and template self-overwrite."""
    raw = str(dest_dir)
    if not raw or not raw.strip():
        raise ValueError("Destination directory must not be empty.")
    if "\x00" in raw:
        raise ValueError("Destination path contains a NUL byte.")

    dest_path = Path(raw)
    if base_dir is not None:
        base_resolved = Path(base_dir).resolve()
        candidate = (base_resolved / dest_path).resolve() if not dest_path.is_absolute() else dest_path.resolve()
        try:
            candidate.relative_to(base_resolved)
        except ValueError as exc:
            raise ValueError(
                f"Destination {dest_dir!r} escapes allowed base directory {base_resolved}"
            ) from exc
    else:
        if ".." in dest_path.parts:
            raise ValueError(f"Destination path must not contain '..' traversal segments: {dest_dir!r}")
        candidate = dest_path.resolve()

    tpl_resolved = template_root.resolve()
    if candidate == tpl_resolved or tpl_resolved in candidate.parents:
        raise ValueError(
            f"Destination {candidate} cannot be inside the template source directory {tpl_resolved}."
        )
    return candidate


def _validate_slug(name: str) -> str:
    cleaned = name.strip()
    if not _SLUG_RE.match(cleaned):
        raise ValueError(
            f"Project name {name!r} must match ^[A-Za-z0-9][A-Za-z0-9_-]{{0,63}}$ (letters, digits, _, -)."
        )
    return cleaned


def _ignore_copy(_src_dir: str, names: list[str]) -> set[str]:
    ignored = set()
    for n in names:
        if n in _IGNORED_NAMES or n.endswith((".pyc", ".pyo")):
            ignored.add(n)
    return ignored


def _copy_channel_brand_assets(dest: Path, repo_root: Path) -> list[str]:
    """Copy channel logos (assets/brand/logo_nobg.png and assets/brand/*.svg) from repo_root/assets/brand/ when present."""
    src_brand = repo_root / "assets" / "brand"
    if not src_brand.is_dir():
        return []
    dst_brand = dest / "brand"
    dst_brand.mkdir(parents=True, exist_ok=True)
    copied: list[str] = []

    logo_png = src_brand / "logo_nobg.png"
    if logo_png.is_file():
        shutil.copy2(logo_png, dst_brand / logo_png.name)
        copied.append(f"brand/{logo_png.name}")

    for svg_file in sorted(src_brand.glob("*.svg")):
        if svg_file.is_file():
            shutil.copy2(svg_file, dst_brand / svg_file.name)
            copied.append(f"brand/{svg_file.name}")
    return copied


def _apply_customizations(dest: Path, title: str | None, name: str | None) -> None:
    """Apply optional --name and --title customizations to the scaffolded project."""
    if name:
        mk_path = dest / "Makefile"
        if mk_path.is_file():
            content = mk_path.read_text(encoding="utf-8")
            updated = re.sub(r"^NAME\s*\?=\s*.*$", f"NAME ?= {name}", content, count=1, flags=re.MULTILINE)
            mk_path.write_text(updated, encoding="utf-8")

    if title:
        clean_title = " ".join(title.splitlines()).strip()
        if "غوغل" in clean_title:
            raise ValueError("Episode title must use 'كوكل' (never 'غوغل').")
        if clean_title:
            script_path = dest / "data" / "script_ar.txt"
            if script_path.is_file():
                lines = script_path.read_text(encoding="utf-8").splitlines()
                if lines:
                    parts = lines[0].split("\t")
                    if len(parts) >= 2:
                        lines[0] = f"{parts[0]}\t{clean_title}"
                    else:
                        lines[0] = f"{clean_title}\t{clean_title}"
                    script_path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def resolve_episode_dest(
    dest_dir: str | Path,
    *,
    in_videos: bool = False,
    repo_root: str | Path | None = None,
) -> Path:
    """Resolve an episode destination directory, optionally placing bare slugs under ``videos/<video-name>/``."""
    raw = str(dest_dir).strip()
    if not raw:
        raise ValueError("Destination directory must not be empty.")
    if in_videos:
        slug = _validate_slug(raw)
        root = Path(repo_root).resolve() if repo_root is not None else TEMPLATE_ROOT.parent.resolve()
        return root / "videos" / slug
    return Path(raw)


def scaffold_project(
    dest_dir: str | Path,
    *,
    title: str | None = None,
    name: str | None = None,
    base_dir: str | Path | None = None,
    force: bool = False,
    in_videos: bool = False,
    template_root: Path | None = None,
    repo_root: Path | None = None,
) -> Path:
    """Create a ready-to-render episode workspace from the studio template."""
    tpl = (template_root or TEMPLATE_ROOT).resolve()
    root_dir = (repo_root or tpl.parent).resolve()
    target_dir = resolve_episode_dest(dest_dir, in_videos=in_videos, repo_root=root_dir)
    dest = _validate_dest(target_dir, base_dir=base_dir, template_root=tpl)
    validated_name = _validate_slug(name) if name is not None else (
        _validate_slug(str(dest_dir)) if in_videos else None
    )
    if title and "غوغل" in title:
        raise ValueError("Episode title must use 'كوكل' (never 'غوغل').")

    if dest.exists():
        if not dest.is_dir():
            raise FileExistsError(f"Destination exists and is not a directory: {dest}")
        if any(dest.iterdir()) and not force:
            raise FileExistsError(
                f"Destination directory is not empty: {dest} (pass --force to overwrite)"
            )

    dest.mkdir(parents=True, exist_ok=True)

    for rel_file in _CANONICAL_FILES:
        src_file = tpl / rel_file
        if src_file.is_file():
            shutil.copy2(src_file, dest / rel_file)

    for rel_dir in _CANONICAL_DIRS:
        src_dir = tpl / rel_dir
        if src_dir.is_dir():
            shutil.copytree(src_dir, dest / rel_dir, ignore=_ignore_copy, dirs_exist_ok=True)

    _copy_channel_brand_assets(dest, root_dir)

    for work_dir in _EMPTY_WORK_DIRS:
        target = dest / work_dir
        target.mkdir(parents=True, exist_ok=True)
        gitkeep = target / ".gitkeep"
        if not gitkeep.exists():
            gitkeep.write_text("", encoding="utf-8")

    _apply_customizations(dest, title=title, name=validated_name)
    return dest


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Scaffold a ready-to-render Manim studio episode workspace from template/."
    )
    parser.add_argument("dest_dir", help="Destination directory for the new episode project.")
    parser.add_argument("--title", default=None, help="Episode title (applied to data/script_ar.txt).")
    parser.add_argument("--name", default=None, help="Short project slug for Makefile NAME (e.g. ep01_cloud).")
    parser.add_argument(
        "--base-dir",
        default=None,
        help="Optional base directory containment boundary; rejects any destination escaping it.",
    )
    parser.add_argument(
        "--in-videos",
        action="store_true",
        help="Interpret dest_dir as a video slug and scaffold under videos/<slug>/.",
    )
    parser.add_argument("--force", action="store_true", help="Allow scaffolding into a non-empty directory.")
    args = parser.parse_args(argv)

    try:
        dest = scaffold_project(
            args.dest_dir,
            title=args.title,
            name=args.name,
            base_dir=args.base_dir,
            force=args.force,
            in_videos=args.in_videos,
        )
    except (ValueError, FileExistsError, OSError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1

    print(f"Scaffolded Manim studio project at: {dest}")
    print("Next steps:")
    print(f"  cd {dest}")
    print("  make preflight")
    print("  make demo")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
