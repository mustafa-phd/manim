#!/usr/bin/env python3
"""Bundle deliverables with SHA-256 checksums and a structured manifest (audit trail for institutional delivery).

  python pipeline/package_delivery.py --out videos/iraq-digital-govt/name_v3_package --files name_v3.mp4 captions.ar.srt thumbnail.jpg \\
      [--chapters videos/iraq-digital-govt/metadata_seo.md] [--metadata videos/iraq-digital-govt/metadata_seo.md] \\
      [--sources plan/sources.json] [--qc qc/qc.json] [--meta title="..." --meta language=ar]

Writes <out>/<files>, optional chapters.txt, checksums.sha256 (verify: cd <out> && sha256sum -c checksums.sha256)
and structured manifest.json.
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import struct
import subprocess
import tempfile
from datetime import UTC, datetime
from pathlib import Path

try:
    from pipeline.common import (
        _atomic_write_bytes,
        _atomic_write_text,
        _safe_ffmpeg_io_path,
        bootstrap_cli_package as _bootstrap_cli_package,
        run_subprocess,
        sha256_file,
    )
except ImportError:
    from common import (  # type: ignore[no-redef]
        _atomic_write_bytes,
        _atomic_write_text,
        _safe_ffmpeg_io_path,
        bootstrap_cli_package as _bootstrap_cli_package,
        run_subprocess,
        sha256_file,
    )

_bootstrap_cli_package(__package__, __file__)

try:
    from pipeline.captions import parse_subtitle_end_seconds as parse_subtitle_end_seconds
    from pipeline.episode import (
        DEFAULT_FFPROBE_TIMEOUT,
        parse_chapters_file,
        parse_timestamp_seconds,
    )
except ImportError:
    from captions import parse_subtitle_end_seconds as parse_subtitle_end_seconds  # type: ignore[no-redef]
    from episode import (  # type: ignore[no-redef]
        DEFAULT_FFPROBE_TIMEOUT,
        parse_chapters_file,
        parse_timestamp_seconds,
    )

RESERVED_NAMES = frozenset({"checksums.sha256", "manifest.json"})
CHAPTERS_FILENAME = "chapters.txt"
VIDEO_EXTENSIONS = frozenset({
    ".mp4", ".mov", ".mkv", ".webm", ".avi", ".m4v",
})
IMAGE_EXTENSIONS = frozenset({
    ".png", ".jpg", ".jpeg", ".webp", ".avif", ".jxl",
})
MEDIA_EXTENSIONS = VIDEO_EXTENSIONS | frozenset({
    ".wav", ".mp3", ".m4a", ".aac", ".flac", ".ogg", ".opus",
})
# Official C2PA ISO BMFF UUID box identifier (C2PA Technical Specification v2.1)
C2PA_JUMBF_UUID = bytes.fromhex("d8fec3d61b0e483c92975828877ec481")
C2PA_POLICIES = ("strip", "preserve")


def is_image_file(path: str | Path) -> bool:
    """Return True if path has a still image extension subject to C2PA JUMBF inspection."""
    return Path(path).suffix.lower() in IMAGE_EXTENSIONS


def inspect_c2pa_jumbf(path: str | Path) -> dict[str, object]:
    """Headless-safe C2PA JUMBF manifest detector for MP4/MOV, PNG, and JPEG deliverables.

    Scans container boxes/chunks directly without external C2PA binaries so CI and
    packaging gates detect unintended Content Credentials that would trigger irremovable
    YouTube GenAI disclosure labels.
    """
    p = Path(path)
    ext = p.suffix.lower()
    if not p.is_file():
        return {"path": str(p), "format": ext.lstrip("."), "has_c2pa": False, "markers": []}

    markers: list[str] = []
    if ext in {".mp4", ".mov", ".m4v", ".m4a", ".avif"}:
        file_size = p.stat().st_size
        with open(p, "rb") as fh:
            pos = 0
            while pos + 8 <= file_size:
                fh.seek(pos)
                hdr = fh.read(8)
                if len(hdr) < 8:
                    break
                size, box_type = struct.unpack(">I4s", hdr)
                data_start = pos + 8
                if size == 1:
                    ext_sz = fh.read(8)
                    if len(ext_sz) < 8:
                        break
                    size = struct.unpack(">Q", ext_sz)[0]
                    data_start = pos + 16
                elif size == 0:
                    size = file_size - pos
                if size < (data_start - pos) or pos + size > file_size:
                    break
                if box_type == b"uuid":
                    fh.seek(data_start)
                    uuid_bytes = fh.read(16)
                    if uuid_bytes == C2PA_JUMBF_UUID:
                        markers.append("isobmff:uuid:c2pa_jumbf")
                elif box_type == b"jumb":
                    fh.seek(data_start)
                    snippet = fh.read(min(256, pos + size - data_start)).lower()
                    if b"c2pa" in snippet:
                        markers.append("isobmff:jumb:c2pa")
                pos += size
    elif ext == ".png":
        with open(p, "rb") as fh:
            sig = fh.read(8)
            if sig == b"\x89PNG\r\n\x1a\n":
                while True:
                    ch_hdr = fh.read(8)
                    if len(ch_hdr) < 8:
                        break
                    length, ch_type = struct.unpack(">I4s", ch_hdr)
                    if ch_type == b"caBX":
                        markers.append("png:caBX")
                    elif ch_type in {b"tEXt", b"iTXt", b"zTXt"} and length <= 65536:
                        body = fh.read(length)
                        fh.seek(4, 1)  # skip CRC
                        if b"c2pa" in body.lower():
                            markers.append(f"png:{ch_type.decode('ascii')}:c2pa")
                        continue
                    fh.seek(length + 4, 1)
    elif ext in {".jpg", ".jpeg"}:
        data = p.read_bytes()
        if data.startswith(b"\xff\xd8"):
            idx = 2
            n = len(data)
            while idx + 4 <= n:
                if data[idx] != 0xFF:
                    break
                marker = data[idx + 1]
                if marker in (0xD9, 0xDA):  # EOI or SOS
                    break
                seg_len = struct.unpack(">H", data[idx + 2:idx + 4])[0]
                if seg_len < 2 or idx + 2 + seg_len > n:
                    break
                if marker == 0xEB:  # APP11 (JUMBF)
                    payload = data[idx + 4:idx + 2 + seg_len]
                    if b"c2pa" in payload.lower() or b"jumb" in payload.lower():
                        markers.append("jpeg:APP11:c2pa_jumbf")
                idx += 2 + seg_len

    return {
        "path": str(p),
        "format": ext.lstrip("."),
        "has_c2pa": bool(markers),
        "markers": sorted(set(markers)),
    }


def _strip_c2pa_png(src: Path, dst: Path) -> bool:
    raw = src.read_bytes()
    if not raw.startswith(b"\x89PNG\r\n\x1a\n"):
        shutil.copy2(src, dst)
        return False
    out = bytearray(raw[:8])
    pos = 8
    n = len(raw)
    stripped = False
    while pos + 12 <= n:
        length, ch_type = struct.unpack(">I4s", raw[pos:pos + 8])
        chunk_end = pos + 12 + length
        if chunk_end > n:
            out.extend(raw[pos:])
            break
        chunk_data = raw[pos + 8:pos + 8 + length]
        is_c2pa_chunk = ch_type == b"caBX" or (
            ch_type in {b"tEXt", b"iTXt", b"zTXt"} and b"c2pa" in chunk_data.lower()
        )
        if is_c2pa_chunk:
            stripped = True
        else:
            out.extend(raw[pos:chunk_end])
        pos = chunk_end
    _atomic_write_bytes(dst, bytes(out))
    return stripped


def _strip_c2pa_jpeg(src: Path, dst: Path) -> bool:
    raw = src.read_bytes()
    if not raw.startswith(b"\xff\xd8"):
        shutil.copy2(src, dst)
        return False
    out = bytearray(raw[:2])
    idx = 2
    n = len(raw)
    stripped = False
    while idx + 4 <= n:
        if raw[idx] != 0xFF:
            out.extend(raw[idx:])
            break
        marker = raw[idx + 1]
        if marker in (0xD9, 0xDA):
            out.extend(raw[idx:])
            break
        seg_len = struct.unpack(">H", raw[idx + 2:idx + 4])[0]
        seg_end = idx + 2 + seg_len
        if seg_len < 2 or seg_end > n:
            out.extend(raw[idx:])
            break
        payload = raw[idx + 4:seg_end]
        if marker == 0xEB and (b"c2pa" in payload.lower() or b"jumb" in payload.lower()):
            stripped = True
        else:
            out.extend(raw[idx:seg_end])
        idx = seg_end
    _atomic_write_bytes(dst, bytes(out))
    return stripped


def _strip_c2pa_mp4(src: Path, dst: Path, *, timeout: float) -> bool:
    ffmpeg_bin = shutil.which("ffmpeg")
    if not ffmpeg_bin:
        raise RuntimeError(
            "ffmpeg not found on PATH: install FFmpeg to strip C2PA metadata from MP4/MOV deliverables"
        )
    ffprobe_bin = ensure_ffprobe()
    scan = inspect_c2pa_jumbf(src)
    if not scan["has_c2pa"]:
        if src.resolve() != dst.resolve():
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dst)
        return False

    safe_src = _safe_ffmpeg_io_path(src)
    probe_proc = run_subprocess(
        [
            ffprobe_bin, "-v", "error",
            "-show_entries", "stream=index:stream_tags=language",
            "-of", "json", "-i", safe_src,
        ],
        check=True,
        on_error="raise",
        timeout=timeout,
    )
    probe_payload = json.loads(probe_proc.stdout or "{}")
    lang_args: list[str] = []
    for stream in probe_payload.get("streams") or []:
        if not isinstance(stream, dict):
            continue
        idx = stream.get("index")
        tags = stream.get("tags") if isinstance(stream.get("tags"), dict) else {}
        lang = str(tags.get("language") or "").strip()
        if isinstance(idx, int) and lang:
            lang_args.extend([f"-metadata:s:{idx}", f"language={lang}"])

    dst.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="c2pa_clean_", dir=str(dst.parent)) as tmp_dir:
        tmp_remux = Path(tmp_dir) / f"remux{dst.suffix}"
        safe_tmp = _safe_ffmpeg_io_path(tmp_remux)
        run_subprocess(
            [
                ffmpeg_bin, "-hide_banner", "-v", "error", "-y",
                "-i", safe_src, "-map", "0", "-c", "copy", "-map_metadata", "-1",
                *lang_args, "-use_editlist", "0",
                "-movflags", "+faststart+negative_cts_offsets", safe_tmp,
            ],
            check=True,
            on_error="raise",
            timeout=timeout,
        )
        if not tmp_remux.is_file() or tmp_remux.stat().st_size == 0:
            raise RuntimeError(f"FFmpeg C2PA remux produced no output for {src.name}")
        post_scan = inspect_c2pa_jumbf(tmp_remux)
        if post_scan["has_c2pa"]:
            raise RuntimeError(
                f"C2PA JUMBF markers persisted after FFmpeg remux of {src.name}: {post_scan['markers']}"
            )
        run_subprocess(
            [ffmpeg_bin, "-hide_banner", "-v", "error", "-xerror", "-i", safe_tmp, "-f", "null", "-"],
            check=True,
            on_error="raise",
            timeout=timeout,
        )
        os.replace(tmp_remux, dst)
    return True


def strip_c2pa_metadata(
    src_path: str | Path,
    dst_path: str | Path,
    *,
    timeout: float = DEFAULT_FFPROBE_TIMEOUT,
) -> bool:
    """Losslessly strip C2PA JUMBF boxes/chunks from PNG, JPEG, or MP4/MOV deliverables.

    Returns True when C2PA data was removed and written to ``dst_path``.
    """
    src = Path(src_path)
    dst = Path(dst_path)
    ext = src.suffix.lower()
    if ext == ".png":
        return _strip_c2pa_png(src, dst)
    if ext in {".jpg", ".jpeg"}:
        return _strip_c2pa_jpeg(src, dst)
    if ext in {".mp4", ".mov", ".m4v", ".m4a"}:
        return _strip_c2pa_mp4(src, dst, timeout=timeout)
    shutil.copy2(src, dst)
    return False


def is_video_file(path: str | Path) -> bool:
    """Return True if path has a video master container extension."""
    return Path(path).suffix.lower() in VIDEO_EXTENSIONS


def is_media_file(path: str | Path) -> bool:
    """Return True if path has an audio or video media container extension."""
    return Path(path).suffix.lower() in MEDIA_EXTENSIONS


def sha256(path):
    return sha256_file(path)


def ensure_ffprobe():
    """Verify `ffprobe` is available on PATH, raising a clear RuntimeError if missing."""
    ffprobe_bin = shutil.which("ffprobe")
    if not ffprobe_bin:
        raise RuntimeError(
            "ffprobe not found on PATH: install FFmpeg/ffprobe to inspect media deliverables (e.g. apt install ffmpeg)"
        )
    return ffprobe_bin


def media_facts(path, timeout: float = DEFAULT_FFPROBE_TIMEOUT):
    ffprobe_bin = ensure_ffprobe()
    safe_path = _safe_ffmpeg_io_path(path, label="ffprobe path")
    try:
        p = run_subprocess(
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
            check=False,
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


def format_chapters_txt(chapters: list[dict[str, object]]) -> str:
    """Format parsed chapter entries into YouTube-ready plain-text `chapters.txt`."""
    return "\n".join(f"{c['timestamp']} {c['title']}" for c in chapters) + "\n"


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


def _build_package_arg_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--files", nargs="+", required=True)
    ap.add_argument("--chapters", help="Path to chapters source (metadata_seo.md, localization_manifest.json, or chapters.txt)")
    ap.add_argument("--metadata", help="Path to metadata file (e.g. videos/<episode>/metadata_seo.md) to bundle")
    ap.add_argument("--sources", help="Path to sources catalog/export (e.g. plan/sources.json) to bundle")
    ap.add_argument("--qc")
    ap.add_argument("--meta", action="append", default=[], help="key=value")
    ap.add_argument("--timeout", type=float, default=DEFAULT_FFPROBE_TIMEOUT, help="ffprobe timeout in seconds")
    ap.add_argument(
        "--allow-missing-masters",
        action="store_true",
        help="Allow packaging deliverables without any video master (.mp4/.mov/.mkv/.webm/.avi/.m4v)",
    )
    ap.add_argument(
        "--c2pa-policy",
        choices=C2PA_POLICIES,
        default="strip",
        help="C2PA JUMBF manifest policy for media/image deliverables: 'strip' (default) or 'preserve' (opt-in).",
    )
    return ap


def _stage_deliverable_file(
    src: Path,
    out: Path,
    *,
    c2pa_policy: str,
    timeout: float,
    chapters: list[dict],
    c2pa_state: dict[str, list],
) -> dict[str, object]:
    target_name = _target_package_name(src)
    dst = out / target_name
    if dst.exists():
        raise SystemExit(f"Output collision: {dst} already exists")
    c2pa_info: dict[str, object] | None = None
    if is_media_file(src) or is_image_file(src):
        scan = inspect_c2pa_jumbf(src)
        has_c2pa = bool(scan["has_c2pa"])
        action = "clean"
        if has_c2pa:
            c2pa_state["detected"].append(target_name)
            if c2pa_policy == "strip":
                strip_c2pa_metadata(src, dst, timeout=timeout)
                post_scan = inspect_c2pa_jumbf(dst)
                if post_scan["has_c2pa"]:
                    raise ValueError(f"Failed to strip C2PA JUMBF metadata from {target_name}")
                action = "stripped"
                c2pa_state["stripped"].append(target_name)
            else:
                shutil.copy2(src, dst)
                action = "preserved"
                c2pa_state["preserved"].append(target_name)
        else:
            shutil.copy2(src, dst)
        c2pa_info = {
            "file": target_name,
            "has_c2pa_input": has_c2pa,
            "markers": scan["markers"],
            "policy": c2pa_policy,
            "action": action,
        }
        c2pa_state["entries"].append(c2pa_info)
    else:
        shutil.copy2(src, dst)
    facts = media_facts(dst, timeout=timeout) if is_media_file(dst) else None
    if chapters and facts and facts.get("duration") is not None:
        try:
            media_dur = float(facts["duration"])
        except (TypeError, ValueError):
            media_dur = None
        if media_dur is not None and int(chapters[-1]["start_seconds"]) >= media_dur:
            raise ValueError(
                f"Chapter timeline drift: last chapter ({chapters[-1]['timestamp']} = "
                f"{chapters[-1]['start_seconds']}s) >= media duration ({media_dur:.3f}s) in {target_name}"
            )
    return {
        "name": target_name,
        "role": "deliverable",
        "bytes": dst.stat().st_size,
        "sha256": sha256(dst),
        "media": facts,
        "c2pa": c2pa_info,
    }


def _stage_auxiliary_files(
    out: Path,
    *,
    metadata_src: Path | None,
    sources_src: Path | None,
    chapters: list[dict],
    entries: list[dict[str, object]],
) -> tuple[dict | None, dict | None, str | None]:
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
        _atomic_write_text(ch_dst, format_chapters_txt(chapters), encoding="utf-8")
        entries.append({
            "name": chapters_file_name,
            "role": "chapters",
            "bytes": ch_dst.stat().st_size,
            "sha256": sha256(ch_dst),
            "media": None,
        })
    return metadata_entry, sources_entry, chapters_file_name


def main(argv=None):
    a = _build_package_arg_parser().parse_args(argv)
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
        if not any(is_video_file(src) for src in primary_sources) and not a.allow_missing_masters:
            raise ValueError(
                "Missing required video master deliverable (.mp4/.mov/.mkv/.webm/.avi/.m4v) in --files; "
                "pass a rendered master video or explicitly pass --allow-missing-masters."
            )
        if any(is_media_file(src) for src in primary_sources):
            ensure_ffprobe()
    except (ValueError, FileNotFoundError, RuntimeError, json.JSONDecodeError) as exc:
        raise SystemExit(str(exc)) from exc

    if chapters:
        last_ch_sec = int(chapters[-1]["start_seconds"])
        for src in validated_all:
            if src.suffix.lower() in {".srt", ".vtt"}:
                sub_end = parse_subtitle_end_seconds(src)
                if sub_end is not None and last_ch_sec >= sub_end:
                    raise SystemExit(
                        f"Chapter timeline drift: last chapter ({chapters[-1]['timestamp']} = {last_ch_sec}s) "
                        f">= bundled caption end ({sub_end:.3f}s) in {src.name}"
                    )

    cursor = n_primary
    metadata_src = validated_all[cursor] if a.metadata else None
    cursor += int(bool(a.metadata))
    sources_src = validated_all[cursor] if a.sources else None

    out.mkdir(parents=True)
    entries: list[dict[str, object]] = []
    c2pa_state: dict[str, list] = {"entries": [], "detected": [], "stripped": [], "preserved": []}
    try:
        for src in primary_sources:
            entries.append(
                _stage_deliverable_file(
                    src, out, c2pa_policy=a.c2pa_policy, timeout=a.timeout,
                    chapters=chapters, c2pa_state=c2pa_state,
                )
            )
        metadata_entry, sources_entry, chapters_file_name = _stage_auxiliary_files(
            out, metadata_src=metadata_src, sources_src=sources_src, chapters=chapters, entries=entries
        )
    except (RuntimeError, ValueError) as exc:
        shutil.rmtree(out, ignore_errors=True)
        raise SystemExit(str(exc)) from exc

    _atomic_write_text(
        out / "checksums.sha256",
        "".join(f"{e['sha256']}  {e['name']}\n" for e in entries),
        encoding="utf-8",
    )
    qc = json.loads(Path(a.qc).read_text(encoding="utf-8")) if a.qc and Path(a.qc).exists() else None
    manifest = {
        "schema_version": "1.1.0",
        "created_utc": datetime.now(UTC).isoformat(timespec="seconds"),
        "files": entries,
        "chapters_file": chapters_file_name,
        "chapters": chapters,
        "metadata": metadata_entry,
        "sources": sources_entry,
        "checksums_file": "checksums.sha256",
        "qc_status": qc["status"] if qc else None,
        "qc_findings": qc["findings"] if qc else None,
        "c2pa_audit": {
            "policy": a.c2pa_policy,
            "scanned_count": len(c2pa_state["entries"]),
            "detected_files": c2pa_state["detected"],
            "stripped_files": c2pa_state["stripped"],
            "preserved_files": c2pa_state["preserved"],
            "entries": c2pa_state["entries"],
        },
        "meta": dict(m.split("=", 1) for m in a.meta),
    }
    _atomic_write_text(
        out / "manifest.json",
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    print(f"packaged {len(entries)} files -> {out} (chapters: {len(chapters)}, qc: {manifest['qc_status']})")


__all__ = [
    "C2PA_JUMBF_UUID",
    "C2PA_POLICIES",
    "CHAPTERS_FILENAME",
    "DEFAULT_FFPROBE_TIMEOUT",
    "IMAGE_EXTENSIONS",
    "MEDIA_EXTENSIONS",
    "RESERVED_NAMES",
    "VIDEO_EXTENSIONS",
    "ensure_ffprobe",
    "format_chapters_txt",
    "inspect_c2pa_jumbf",
    "is_image_file",
    "is_media_file",
    "is_video_file",
    "main",
    "media_facts",
    "parse_chapters_file",
    "parse_subtitle_end_seconds",
    "parse_timestamp_seconds",
    "sha256",
    "strip_c2pa_metadata",
    "subprocess",
    "validate_package_files",
]


if __name__ == "__main__":
    main()
