#!/usr/bin/env python3
"""Bundle deliverables with SHA-256 checksums and a structured manifest (audit trail for institutional delivery).

  python package_delivery.py --out deliver/name_v3_package --files name_v3.mp4 captions.ar.srt thumbnail.jpg \\
      [--chapters deliver/metadata_seo.md] [--metadata deliver/metadata_seo.md] \\
      [--sources plan/sources.json] [--qc qc/qc.json] [--meta title="..." --meta language=ar]

Writes <out>/<files>, optional chapters.txt, checksums.sha256 (verify: cd <out> && sha256sum -c checksums.sha256)
and structured manifest.json.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import shutil
import subprocess
from datetime import datetime, timezone
from pathlib import Path


RESERVED_NAMES = frozenset({"checksums.sha256", "manifest.json"})
CHAPTERS_FILENAME = "chapters.txt"
DEFAULT_FFPROBE_TIMEOUT = 30.0
MEDIA_EXTENSIONS = frozenset({
    ".mp4", ".mov", ".mkv", ".webm", ".avi", ".m4v",
    ".wav", ".mp3", ".m4a", ".aac", ".flac", ".ogg", ".opus",
})
SHORT_DELIVERABLE_RE = re.compile(
    r"(?:^captions_short(?:[_\-.]|$)|^shorts?(?:\d+)?(?:[_\-.]|$)|_short_\d+x\d+|_shorts?(?:\d+)?\.(?:mp4|mov|mkv|webm))",
    re.IGNORECASE,
)


def is_media_file(path: str | Path) -> bool:
    """Return True if path has an audio or video media container extension."""
    return Path(path).suffix.lower() in MEDIA_EXTENSIONS


def is_short_deliverable(path: str | Path) -> bool:
    """Return True if path belongs to a vertical Short deliverable (captions or video).

    Short deliverables have 30-60s durations and must not be checked against
    long-form episode chapter timestamps.
    """
    p = Path(path)
    if SHORT_DELIVERABLE_RE.search(p.name):
        return True
    return any(part.lower() == "shorts" for part in p.parts[:-1])

_MD_CHAPTER_RE = re.compile(r"-\s+`(\d{2}:\d{2}(?::\d{2})?)`\s+(.+)")
_TXT_CHAPTER_RE = re.compile(r"^(\d{2}:\d{2}(?::\d{2})?)\s+(.+)$")
_SUBTITLE_END_RE = re.compile(
    r"(?:\d{1,2}:)?\d{2}:\d{2}[,.]\d{3}\s*-->\s*(?:(\d{1,2}):)?(\d{2}):(\d{2})[,.](\d{3})"
)


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def ensure_ffprobe():
    """Verify `ffprobe` is available on PATH, raising a clear RuntimeError if missing."""
    ffprobe_bin = shutil.which("ffprobe")
    if not ffprobe_bin:
        raise RuntimeError(
            "ffprobe not found on PATH: install FFmpeg/ffprobe to inspect media deliverables (e.g. apt install ffmpeg)"
        )
    return ffprobe_bin


def _safe_ffprobe_path(path) -> str:
    """Reject ASCII control characters and guard leading-hyphen relative paths against CLI flag parsing."""
    raw = str(path)
    if not raw:
        raise ValueError("ffprobe path must not be empty")
    if any(ord(ch) < 0x20 or ord(ch) == 0x7F for ch in raw):
        raise ValueError(f"Unsafe ffprobe path {raw!r}: ASCII control characters are forbidden")
    if raw.startswith("-") and raw != "-":
        return f"./{raw}"
    return raw


def media_facts(path, timeout: float = DEFAULT_FFPROBE_TIMEOUT):
    ffprobe_bin = ensure_ffprobe()
    safe_path = _safe_ffprobe_path(path)
    try:
        p = subprocess.run(
            [
                ffprobe_bin,
                "-v",
                "error",
                "-show_entries",
                "stream=codec_name,codec_type,width,height,r_frame_rate,pix_fmt,sample_rate:format=duration",
                "-of",
                "json",
                "-i",
                safe_path,
            ],
            capture_output=True,
            text=True,
            timeout=timeout,
        )
    except FileNotFoundError as exc:
        raise RuntimeError(
            "ffprobe not found on PATH: install FFmpeg/ffprobe to inspect media deliverables (e.g. apt install ffmpeg)"
        ) from exc
    except subprocess.TimeoutExpired as exc:
        raise RuntimeError(
            f"ffprobe timed out after {timeout}s while inspecting {path}"
        ) from exc
    if p.returncode:
        return None
    j = json.loads(p.stdout or "{}")
    return {"streams": j.get("streams"), "duration": j.get("format", {}).get("duration")} if j.get("streams") else None


def parse_timestamp_seconds(ts: str) -> int:
    """Parse MM:SS or HH:MM:SS timestamp into integer seconds."""
    parts = ts.strip().split(":")
    if len(parts) == 2:
        mm, ss = int(parts[0]), int(parts[1])
        if mm < 0 or not (0 <= ss < 60):
            raise ValueError(f"Invalid chapter timestamp: {ts!r}")
        return mm * 60 + ss
    if len(parts) == 3:
        hh, mm, ss = int(parts[0]), int(parts[1]), int(parts[2])
        if hh < 0 or not (0 <= mm < 60) or not (0 <= ss < 60):
            raise ValueError(f"Invalid chapter timestamp: {ts!r}")
        return hh * 3600 + mm * 60 + ss
    raise ValueError(f"Unsupported chapter timestamp format: {ts!r}")


def parse_chapters_file(path: Path | str) -> list[dict[str, object]]:
    """Parse and validate chapters from Markdown (`metadata_seo.md`), JSON (`localization_manifest.json`), or plain text."""
    src = Path(path)
    if not src.exists():
        raise FileNotFoundError(f"Chapters file not found: {src}")
    if not src.is_file():
        raise ValueError(f"Chapters path is not a regular file: {src}")

    raw_text = src.read_text(encoding="utf-8")
    chapters: list[dict[str, object]] = []

    if src.suffix.lower() == ".json":
        payload = json.loads(raw_text)
        raw_items = payload.get("chapters", []) if isinstance(payload, dict) else payload
        if not isinstance(raw_items, list):
            raise ValueError(f"Invalid chapters JSON structure in {src}")
        for idx, item in enumerate(raw_items, start=1):
            if not isinstance(item, dict) or "timestamp" not in item:
                raise ValueError(f"Malformed chapter entry #{idx} in {src}")
            ts_str = str(item["timestamp"]).strip()
            sec = parse_timestamp_seconds(ts_str)
            title = str(item.get("title_ar") or item.get("title") or item.get("title_en") or "").strip()
            if not title:
                raise ValueError(f"Empty chapter title at entry #{idx} in {src}")
            entry: dict[str, object] = {
                "index": idx,
                "timestamp": ts_str,
                "start_seconds": sec,
                "title": title,
            }
            if item.get("title_en"):
                entry["title_en"] = str(item["title_en"]).strip()
            chapters.append(entry)
    else:
        md_sec = re.search(r"### الفصول الزمنية \(Chapters\)(.*?)(?=\n### |\n---\n|\n## |\Z)", raw_text, re.S)
        if md_sec:
            for idx, m in enumerate(_MD_CHAPTER_RE.finditer(md_sec.group(1)), start=1):
                ts_str = m.group(1).strip()
                title = m.group(2).strip()
                chapters.append(
                    {
                        "index": idx,
                        "timestamp": ts_str,
                        "start_seconds": parse_timestamp_seconds(ts_str),
                        "title": title,
                    }
                )
        else:
            for raw_line in raw_text.splitlines():
                line = raw_line.strip()
                if not line or line.startswith("#"):
                    continue
                m = _TXT_CHAPTER_RE.match(line)
                if not m:
                    raise ValueError(f"Malformed chapter line in {src}: {line!r}")
                ts_str = m.group(1).strip()
                title = m.group(2).strip()
                chapters.append(
                    {
                        "index": len(chapters) + 1,
                        "timestamp": ts_str,
                        "start_seconds": parse_timestamp_seconds(ts_str),
                        "title": title,
                    }
                )

    if not chapters:
        raise ValueError(f"No chapters found in {src}")
    if chapters[0]["start_seconds"] != 0:
        raise ValueError(
            f"First chapter must start at 00:00, got {chapters[0]['timestamp']!r} in {src}"
        )
    for i in range(1, len(chapters)):
        if int(chapters[i]["start_seconds"]) <= int(chapters[i - 1]["start_seconds"]):
            raise ValueError(
                f"Chapters are not strictly monotonic at chapter {i + 1}: "
                f"{chapters[i]['timestamp']} <= {chapters[i - 1]['timestamp']}"
            )
    return chapters


def format_chapters_txt(chapters: list[dict[str, object]]) -> str:
    """Format parsed chapter entries into YouTube-ready plain-text `chapters.txt`."""
    return "\n".join(f"{c['timestamp']} {c['title']}" for c in chapters) + "\n"


def parse_subtitle_end_seconds(path: Path) -> float | None:
    """Return final cue end time in seconds for an SRT/VTT file, or None if no cues found."""
    matches = list(_SUBTITLE_END_RE.finditer(path.read_text(encoding="utf-8")))
    if not matches:
        return None
    last = matches[-1]
    eh = int(last.group(1)) if last.group(1) else 0
    em, es, ems = int(last.group(2)), int(last.group(3)), int(last.group(4))
    return eh * 3600 + em * 60 + es + ems / 1000.0


def _target_package_name(src: Path) -> str:
    """Return destination filename inside the release package, disambiguating thumbnails/manifest.json."""
    if src.name == "manifest.json" and src.parent.name == "thumbnails":
        return "thumbnails_manifest.json"
    return src.name


def validate_package_files(files, extra_reserved=()):
    """Validate deliverable inputs for existence, reserved-name conflicts, and basename collisions."""
    reserved = RESERVED_NAMES | frozenset(extra_reserved)
    resolved = []
    seen_names = {}
    for f in files:
        src = Path(f)
        if not src.exists():
            raise FileNotFoundError(f"Deliverable file not found: {src}")
        if not src.is_file():
            raise ValueError(f"Deliverable path is not a regular file: {src}")
        name = _target_package_name(src)
        if name in reserved:
            raise ValueError(f"Filename collision with reserved package metadata file: {name!r}")
        if name in seen_names:
            raise ValueError(
                f"Duplicate deliverable filename collision {name!r}: {seen_names[name]} and {src}"
            )
        seen_names[name] = src
        resolved.append(src)
    return resolved


def _summarize_sources_file(src_path: Path, digest: str, size_bytes: int) -> dict[str, object]:
    summary: dict[str, object] = {
        "name": src_path.name,
        "bytes": size_bytes,
        "sha256": digest,
    }
    if src_path.suffix.lower() == ".json":
        try:
            data = json.loads(src_path.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            return summary
        if isinstance(data, dict):
            if "schema_version" in data:
                summary["schema_version"] = data["schema_version"]
            if isinstance(data.get("sources"), list):
                srcs = data["sources"]
                summary["source_count"] = len(srcs)
                summary["verified_count"] = sum(
                    1 for s in srcs if isinstance(s, dict) and s.get("status") == "verified"
                )
    return summary


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--files", nargs="+", required=True)
    ap.add_argument("--chapters", help="Path to chapters source (metadata_seo.md, localization_manifest.json, or chapters.txt)")
    ap.add_argument("--metadata", help="Path to metadata file (e.g. deliver/metadata_seo.md) to bundle")
    ap.add_argument("--sources", help="Path to sources catalog/export (e.g. plan/sources.json) to bundle")
    ap.add_argument("--qc")
    ap.add_argument("--meta", action="append", default=[], help="key=value")
    ap.add_argument("--timeout", type=float, default=DEFAULT_FFPROBE_TIMEOUT, help="ffprobe timeout in seconds")
    a = ap.parse_args(argv)
    out = Path(a.out)
    if out.exists():
        raise SystemExit(f"{out} exists: use a new package name per version")

    extra_reserved = (CHAPTERS_FILENAME,) if a.chapters else ()
    all_inputs = list(a.files)
    if a.metadata:
        all_inputs.append(a.metadata)
    if a.sources:
        all_inputs.append(a.sources)

    try:
        validated_all = validate_package_files(all_inputs, extra_reserved=extra_reserved)
        chapters = parse_chapters_file(a.chapters) if a.chapters else []
        n_primary = len(a.files)
        primary_sources = validated_all[:n_primary]
        has_media_inputs = any(is_media_file(src) for src in primary_sources)
        if has_media_inputs:
            ensure_ffprobe()
    except (ValueError, FileNotFoundError, RuntimeError, json.JSONDecodeError) as exc:
        raise SystemExit(str(exc)) from exc

    # Validate long-form chapters against bundled long-form SRT/VTT captions (excluding Short captions)
    if chapters:
        last_ch_sec = int(chapters[-1]["start_seconds"])
        for src in validated_all:
            if src.suffix.lower() in {".srt", ".vtt"} and not is_short_deliverable(src):
                sub_end = parse_subtitle_end_seconds(src)
                if sub_end is not None and last_ch_sec >= sub_end:
                    raise SystemExit(
                        f"Chapter timeline drift: last chapter ({chapters[-1]['timestamp']} = {last_ch_sec}s) "
                        f">= bundled caption end ({sub_end:.3f}s) in {src.name}"
                    )

    cursor = n_primary
    metadata_src = validated_all[cursor] if a.metadata else None
    if a.metadata:
        cursor += 1
    sources_src = validated_all[cursor] if a.sources else None

    out.mkdir(parents=True)
    entries = []
    try:
        for src in primary_sources:
            target_name = _target_package_name(src)
            dst = out / target_name
            if dst.exists():
                raise SystemExit(f"Output collision: {dst} already exists")
            shutil.copy2(src, dst)
            facts = media_facts(dst, timeout=a.timeout) if is_media_file(dst) else None
            if chapters and facts and facts.get("duration") is not None and not is_short_deliverable(src):
                try:
                    media_dur = float(facts["duration"])
                except (TypeError, ValueError):
                    media_dur = None
                if media_dur is not None and int(chapters[-1]["start_seconds"]) >= media_dur:
                    raise ValueError(
                        f"Chapter timeline drift: last chapter ({chapters[-1]['timestamp']} = "
                        f"{chapters[-1]['start_seconds']}s) >= media duration ({media_dur:.3f}s) in {target_name}"
                    )
            entries.append({"name": target_name, "role": "deliverable", "bytes": dst.stat().st_size, "sha256": sha256(dst), "media": facts})

        metadata_entry = None
        if metadata_src is not None:
            dst = out / metadata_src.name
            shutil.copy2(metadata_src, dst)
            digest = sha256(dst)
            size = dst.stat().st_size
            metadata_entry = {"name": metadata_src.name, "bytes": size, "sha256": digest}
            entries.append({"name": metadata_src.name, "role": "metadata", "bytes": size, "sha256": digest, "media": None})

        sources_entry = None
        if sources_src is not None:
            dst = out / sources_src.name
            shutil.copy2(sources_src, dst)
            digest = sha256(dst)
            size = dst.stat().st_size
            sources_entry = _summarize_sources_file(dst, digest, size)
            entries.append({"name": sources_src.name, "role": "sources", "bytes": size, "sha256": digest, "media": None})

        chapters_file_name = None
        if chapters:
            chapters_file_name = CHAPTERS_FILENAME
            ch_dst = out / chapters_file_name
            ch_dst.write_text(format_chapters_txt(chapters), encoding="utf-8")
            entries.append(
                {
                    "name": chapters_file_name,
                    "role": "chapters",
                    "bytes": ch_dst.stat().st_size,
                    "sha256": sha256(ch_dst),
                    "media": None,
                }
            )
    except (RuntimeError, ValueError) as exc:
        shutil.rmtree(out, ignore_errors=True)
        raise SystemExit(str(exc)) from exc

    (out / "checksums.sha256").write_text("".join(f"{e['sha256']}  {e['name']}\n" for e in entries), encoding="utf-8")
    qc = json.loads(Path(a.qc).read_text(encoding="utf-8")) if a.qc and Path(a.qc).exists() else None
    manifest = {
        "schema_version": "1.1.0",
        "created_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "files": entries,
        "chapters_file": chapters_file_name,
        "chapters": chapters,
        "metadata": metadata_entry,
        "sources": sources_entry,
        "checksums_file": "checksums.sha256",
        "qc_status": qc["status"] if qc else None,
        "qc_findings": qc["findings"] if qc else None,
        "meta": dict(m.split("=", 1) for m in a.meta),
    }
    (out / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"packaged {len(entries)} files -> {out} (chapters: {len(chapters)}, qc: {manifest['qc_status']})")


if __name__ == "__main__":
    main()
