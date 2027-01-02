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
import math
import os
import shutil
import site
import struct
import subprocess
import tempfile
from datetime import UTC, datetime
from pathlib import Path

if __package__ in (None, ""):
    site.addsitedir(str(Path(__file__).resolve().parent.parent))

from pipeline.captions import parse_subtitle_end_seconds as parse_subtitle_end_seconds
from pipeline.common import (
    FFMPEG_LOCAL_PROTOCOL_WHITELIST,
    atomic_copy_file,
    atomic_write_bytes,
    atomic_write_json,
    atomic_write_text,
    bootstrap_cli_package as _bootstrap_cli_package,
    ffprobe_json,
    format_chapters_txt as format_chapters_txt,
    read_json_file,
    run_subprocess,
    safe_ffmpeg_io_path,
    sha256_file,
)
from pipeline.episode import (
    DEFAULT_FFPROBE_TIMEOUT,
    parse_chapters_file,
    parse_timestamp_seconds,
)
from pipeline.qc_core import (
    C2PA_JUMBF_UUID as C2PA_JUMBF_UUID,
    inspect_c2pa_jumbf as inspect_c2pa_jumbf,
)

_bootstrap_cli_package(__package__, __file__)

RESERVED_NAMES = frozenset({"checksums.sha256", "manifest.json"})
CHAPTERS_FILENAME = "chapters.txt"
VIDEO_EXTENSIONS = frozenset({".mp4", ".mov", ".mkv", ".webm", ".avi", ".m4v"})
IMAGE_EXTENSIONS = frozenset({".png", ".jpg", ".jpeg", ".webp", ".avif", ".jxl"})
MEDIA_EXTENSIONS = VIDEO_EXTENSIONS | frozenset({".wav", ".mp3", ".m4a", ".aac", ".flac", ".ogg", ".opus"})
C2PA_POLICIES = ("strip", "preserve")


def is_image_file(path: str | Path) -> bool:
    """Return True if path has a still image extension subject to C2PA JUMBF inspection."""
    return Path(path).suffix.lower() in IMAGE_EXTENSIONS


def _strip_c2pa_png(src: Path, dst: Path) -> bool:
    raw = src.read_bytes()
    if not raw.startswith(b"\x89PNG\r\n\x1a\n"):
        atomic_copy_file(src, dst)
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
    atomic_write_bytes(dst, bytes(out))
    return stripped


def _strip_c2pa_jpeg(src: Path, dst: Path) -> bool:
    raw = src.read_bytes()
    if not raw.startswith(b"\xff\xd8"):
        atomic_copy_file(src, dst)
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
    atomic_write_bytes(dst, bytes(out))
    return stripped


def _strip_c2pa_mp4(src: Path, dst: Path, *, timeout: float) -> bool:
    ffmpeg_bin = shutil.which("ffmpeg")
    if not ffmpeg_bin:
        raise RuntimeError("ffmpeg not found on PATH: install FFmpeg to strip C2PA metadata from MP4/MOV deliverables")
    ffprobe_bin = ensure_ffprobe()
    scan = inspect_c2pa_jumbf(src)
    if not scan["has_c2pa"]:
        if src.resolve() != dst.resolve():
            atomic_copy_file(src, dst)
        return False

    safe_src = safe_ffmpeg_io_path(src)
    probe_proc = run_subprocess(
        [
            ffprobe_bin, "-v", "error",
            "-show_entries", "stream=index:stream_tags=language",
            "-of", "json", "-protocol_whitelist", FFMPEG_LOCAL_PROTOCOL_WHITELIST, "-i", safe_src,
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
        safe_tmp = safe_ffmpeg_io_path(tmp_remux)
        run_subprocess(
            [
                ffmpeg_bin, "-hide_banner", "-v", "error", "-y",
                "-protocol_whitelist", FFMPEG_LOCAL_PROTOCOL_WHITELIST,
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
            raise RuntimeError(f"C2PA JUMBF markers persisted after FFmpeg remux of {src.name}: {post_scan['markers']}")
        run_subprocess(
            [
                ffmpeg_bin, "-hide_banner", "-v", "error", "-xerror",
                "-protocol_whitelist", FFMPEG_LOCAL_PROTOCOL_WHITELIST,
                "-i", safe_tmp, "-f", "null", "-",
            ],
            check=True,
            on_error="raise",
            timeout=timeout,
        )
        os.chmod(tmp_remux, 0o644)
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
    atomic_copy_file(src, dst)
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
    ensure_ffprobe()
    try:
        j = ffprobe_json(
            path,
            entries=("stream=codec_name,codec_type,width,height,r_frame_rate,pix_fmt,sample_rate:format=duration",),
            timeout=timeout,
            check=False,
            runner=run_subprocess,
        )
    except FileNotFoundError as exc:
        raise RuntimeError(
            "ffprobe not found on PATH: install FFmpeg/ffprobe to inspect media deliverables (e.g. apt install ffmpeg)"
        ) from exc
    except subprocess.TimeoutExpired as exc:
        raise RuntimeError(f"ffprobe timed out after {timeout}s while inspecting {path}") from exc
    return {"streams": j.get("streams"), "duration": (j.get("format") or {}).get("duration")} if j.get("streams") else None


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
            raise ValueError(f"Duplicate deliverable filename collision {name!r}: {seen_names[name]} and {src}")
        seen_names[name] = src
        resolved.append(src)
    return resolved


def _summarize_sources_file(src_path: Path, digest: str, size_bytes: int) -> dict[str, object]:
    summary: dict[str, object] = {"name": src_path.name, "bytes": size_bytes, "sha256": digest}
    if src_path.suffix.lower() == ".json":
        try:
            data = read_json_file(src_path)
        except json.JSONDecodeError:
            return summary
        if isinstance(data, dict):
            if "schema_version" in data:
                summary["schema_version"] = data["schema_version"]
            if isinstance(data.get("sources"), list):
                srcs = data["sources"]
                summary["source_count"] = len(srcs)
                summary["verified_count"] = sum(1 for s in srcs if isinstance(s, dict) and s.get("status") == "verified")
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
    ap.add_argument("--allow-missing-masters", action="store_true", help="Allow packaging deliverables without any video master (.mp4/.mov/.mkv/.webm/.avi/.m4v)")
    ap.add_argument("--c2pa-policy", choices=C2PA_POLICIES, default="strip", help="C2PA JUMBF manifest policy for media/image deliverables: 'strip' (default) or 'preserve' (opt-in).")
    ap.add_argument("--clips-dir", help="Optional episode HD clips/ directory to verify with clip-level OCR screening.")
    ap.add_argument("--episode", help="Optional episode slug under videos/<slug> whose clips/ directory should be verified with clip-level OCR.")
    ap.add_argument("--no-check-clip-ocr", action="store_true", help="Explicitly opt out of clip-level OCR screening during packaging.")
    ap.add_argument("--strict-clip-ocr", action="store_true", help="Require an explicit PASS clip OCR check (even when --clips-dir/--episode/--qc are omitted); clip OCR already fails closed on OCR_UNAVAILABLE by default unless --no-check-clip-ocr is passed.")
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
    if dst.exists() or dst.is_symlink():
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
                atomic_copy_file(src, dst)
                action = "preserved"
                c2pa_state["preserved"].append(target_name)
        else:
            atomic_copy_file(src, dst)
        c2pa_info = {
            "file": target_name,
            "has_c2pa_input": has_c2pa,
            "markers": scan["markers"],
            "policy": c2pa_policy,
            "action": action,
        }
        c2pa_state["entries"].append(c2pa_info)
    else:
        atomic_copy_file(src, dst)
    facts = None
    if is_media_file(dst):
        facts = media_facts(dst, timeout=timeout)
        streams = facts.get("streams") if isinstance(facts, dict) else None
        raw_dur = facts.get("duration") if isinstance(facts, dict) else None
        try:
            media_dur = float(raw_dur) if raw_dur is not None else None
        except (TypeError, ValueError):
            media_dur = None
        if not streams or media_dur is None or not math.isfinite(media_dur) or media_dur <= 0.0:
            raise ValueError(
                f"Media probe failed for {target_name}: ffprobe did not return valid streams and a positive finite duration"
            )
        if chapters and int(chapters[-1]["start_seconds"]) >= media_dur:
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


def _pkg_record_aux_file(
    dst: Path,
    role: str,
    entries: list[dict[str, object]],
) -> tuple[str, int]:
    digest = sha256(dst)
    size = dst.stat().st_size
    entries.append({"name": dst.name, "role": role, "bytes": size, "sha256": digest, "media": None})
    return digest, size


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
        if dst.exists() or dst.is_symlink():
            raise SystemExit(f"Output collision: {dst} already exists")
        atomic_copy_file(metadata_src, dst)
        digest, size = _pkg_record_aux_file(dst, "metadata", entries)
        metadata_entry = {"name": metadata_src.name, "bytes": size, "sha256": digest}

    sources_entry = None
    if sources_src is not None:
        dst = out / sources_src.name
        if dst.exists() or dst.is_symlink():
            raise SystemExit(f"Output collision: {dst} already exists")
        atomic_copy_file(sources_src, dst)
        digest, size = _pkg_record_aux_file(dst, "sources", entries)
        sources_entry = _summarize_sources_file(dst, digest, size)

    chapters_file_name = None
    if chapters:
        chapters_file_name = CHAPTERS_FILENAME
        ch_dst = out / chapters_file_name
        atomic_write_text(ch_dst, format_chapters_txt(chapters), encoding="utf-8")
        _pkg_record_aux_file(ch_dst, "chapters", entries)
    return metadata_entry, sources_entry, chapters_file_name


def _pkg_validate_inputs_and_chapters(a) -> tuple[list[Path], list[Path], list[dict]]:
    """Validate CLI inputs, master deliverables, ffprobe availability, and chapter-vs-subtitle timing."""
    extra_reserved = (CHAPTERS_FILENAME,) if a.chapters else ()
    all_inputs = list(a.files) + ([a.metadata] if a.metadata else []) + ([a.sources] if a.sources else [])
    try:
        validated_all = validate_package_files(all_inputs, extra_reserved=extra_reserved)
        chapters = parse_chapters_file(a.chapters) if a.chapters else []
        primary_sources = validated_all[: len(a.files)]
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
            if src.suffix.lower() in {".srt", ".vtt", ".ttml"}:
                try:
                    sub_end = parse_subtitle_end_seconds(src)
                except ValueError as exc:
                    raise SystemExit(str(exc)) from exc
                if sub_end is not None and last_ch_sec >= sub_end:
                    raise SystemExit(
                        f"Chapter timeline drift: last chapter ({chapters[-1]['timestamp']} = {last_ch_sec}s) "
                        f">= bundled caption end ({sub_end:.3f}s) in {src.name}"
                    )
    return validated_all, primary_sources, chapters


def _pkg_parse_qc_summary(qc_arg: str | None) -> tuple[object, object, dict | None]:
    """Load optional QC JSON report and normalize its status, findings, and raw dict."""
    qc = read_json_file(qc_arg) if qc_arg and Path(qc_arg).exists() else None
    if not isinstance(qc, dict):
        return None, None, None
    if qc.get("status") is not None:
        qc_status = qc["status"]
    elif "ok" in qc:
        qc_status = "PASS" if qc["ok"] else "FAIL"
    elif "passed" in qc:
        qc_status = "PASS" if qc["passed"] else "FAIL"
    else:
        qc_status = "UNKNOWN"
    qc_findings = qc.get("findings")
    if qc_findings is None:
        qc_findings = qc.get("violations", qc.get("errors", []))
    return qc_status, qc_findings, qc


def _pkg_extract_qc_clip_ocr(qc: dict | None) -> tuple[str | None, list[str]]:
    """Extract clip_ocr_status and OCR findings from a qc_local JSON report if present."""
    if not isinstance(qc, dict):
        return None, []
    candidates = [qc]
    checks = qc.get("checks")
    if isinstance(checks, dict) and isinstance(checks.get("clips_hd"), dict):
        candidates.append(checks["clips_hd"])
    sub = qc.get("subcommands")
    if isinstance(sub, dict):
        for key in ("audit_clips", "audit_deliver"):
            if isinstance(sub.get(key), dict):
                candidates.append(sub[key])
                sub_checks = sub[key].get("checks")
                if isinstance(sub_checks, dict) and isinstance(sub_checks.get("clips_hd"), dict):
                    candidates.append(sub_checks["clips_hd"])
    for cand in candidates:
        st = cand.get("clip_ocr_status")
        if isinstance(st, str) and st.strip():
            viols = [str(v) for v in (cand.get("violations") or []) if "ocr" in str(v).lower() or "tesseract" in str(v).lower()]
            return st.strip().upper(), viols
    return None, []


def _pkg_evaluate_clip_ocr(a, qc_data: dict | None) -> tuple[str, list[str]]:
    """Run or validate clip-level OCR screening and return (clip_ocr_status, findings).

    Fail-closed by default: missing ``tesseract`` (``OCR_UNAVAILABLE``) raises ``ValueError``
    unless ``--no-check-clip-ocr`` is explicitly passed.
    """
    strict = bool(getattr(a, "strict_clip_ocr", False))
    opt_out = bool(getattr(a, "no_check_clip_ocr", False))
    if opt_out:
        if strict:
            raise ValueError("Clip OCR cannot be skipped with --no-check-clip-ocr when --strict-clip-ocr is enabled")
        return "SKIPPED_OPT_OUT", []

    clips_dir_arg = getattr(a, "clips_dir", None)
    episode_arg = getattr(a, "episode", None)
    has_tesseract = bool(shutil.which("tesseract"))

    if clips_dir_arg or episode_arg:
        repo_root = Path(__file__).resolve().parent.parent
        if clips_dir_arg:
            cdir = Path(clips_dir_arg).resolve()
            ep_dir = cdir.parent if cdir.name == "clips" else cdir
            inferred_root = ep_dir.parent.parent if ep_dir.parent.name == "videos" else ep_dir.parent
        else:
            ep_dir = (repo_root / "videos" / str(episode_arg)).resolve()
            inferred_root = repo_root
        if not has_tesseract:
            raise ValueError(
                "tesseract binary not found on PATH; clip-level OCR screening unavailable "
                "(OCR_UNAVAILABLE, fail-closed — install tesseract or pass --no-check-clip-ocr to opt out)"
            )
        from pipeline import qc_local as _qc_local_mod

        audit = _qc_local_mod.audit_clips_directory(
            episode_dir=ep_dir,
            repo_root=inferred_root,
            require_exists=True,
            require_full_coverage=False,
            check_flat_background=False,
            include_visual_qc=False,
            check_cicp=False,
            check_srgb_fallback=False,
            check_clip_ocr=True,
        )
        status = str(audit.get("clip_ocr_status") or ("PASS" if audit.get("ok") else "FAIL")).upper()
        findings = [str(v) for v in (audit.get("violations") or [])]
        if status != "PASS" or not audit.get("ok"):
            raise ValueError(f"Clip OCR screening failed (status={status}): {'; '.join(findings[:3]) or 'OCR failure'}")
        return "PASS", []

    qc_ocr_status, qc_ocr_findings = _pkg_extract_qc_clip_ocr(qc_data)
    if qc_ocr_status == "FAIL":
        raise ValueError(f"QC report recorded clip OCR failure: {'; '.join(qc_ocr_findings[:3]) or 'clip_ocr_status=FAIL'}")
    if qc_ocr_status == "OCR_UNAVAILABLE":
        raise ValueError(
            f"QC report recorded OCR_UNAVAILABLE (fail-closed): "
            f"{'; '.join(qc_ocr_findings[:3]) or 'install tesseract or pass --no-check-clip-ocr to opt out'}"
        )
    if qc_ocr_status == "PASS":
        return "PASS", []
    if not has_tesseract:
        if strict:
            raise ValueError(
                "tesseract binary not found on PATH; clip-level OCR status is fail-closed OCR_UNAVAILABLE "
                "(install tesseract or pass --no-check-clip-ocr to opt out)"
            )
        return "NOT_CONFIGURED", []
    if qc_ocr_status is not None:
        if strict:
            raise ValueError(f"Strict clip OCR requires PASS, got {qc_ocr_status}")
        return qc_ocr_status, qc_ocr_findings
    if strict:
        raise ValueError("Strict clip OCR requires --clips-dir, --episode, or a --qc report with clip_ocr_status=PASS")
    return "NOT_CONFIGURED", []


def main(argv=None):
    a = _build_package_arg_parser().parse_args(argv)
    out = Path(a.out)
    if out.exists():
        raise SystemExit(f"{out} exists: use a new package name per version")

    validated_all, primary_sources, chapters = _pkg_validate_inputs_and_chapters(a)
    qc_status, qc_findings, qc_data = _pkg_parse_qc_summary(a.qc)
    try:
        clip_ocr_status, clip_ocr_findings = _pkg_evaluate_clip_ocr(a, qc_data)
    except (RuntimeError, ValueError) as exc:
        raise SystemExit(str(exc)) from exc
    cursor = len(a.files)
    metadata_src = validated_all[cursor] if a.metadata else None
    sources_src = validated_all[cursor + int(bool(a.metadata))] if a.sources else None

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

    atomic_write_text(out / "checksums.sha256", "".join(f"{e['sha256']}  {e['name']}\n" for e in entries), encoding="utf-8")
    manifest = {
        "schema_version": "1.1.0",
        "created_utc": datetime.now(UTC).isoformat(timespec="seconds"),
        "files": entries,
        "chapters_file": chapters_file_name,
        "chapters": chapters,
        "metadata": metadata_entry,
        "sources": sources_entry,
        "checksums_file": "checksums.sha256",
        "qc_status": qc_status,
        "qc_findings": qc_findings,
        "clip_ocr_status": clip_ocr_status,
        "clip_ocr_findings": clip_ocr_findings,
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
    atomic_write_json(out / "manifest.json", manifest)
    print(
        f"packaged {len(entries)} files -> {out} "
        f"(chapters: {len(chapters)}, qc: {manifest['qc_status']}, clip_ocr: {clip_ocr_status})"
    )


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
