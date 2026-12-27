#!/usr/bin/env python3
"""Bundle deliverables with SHA-256 checksums and a manifest (audit trail for institutional delivery).

  python package_delivery.py --out deliver/name_v3_package --files name_v3.mp4 captions.ar.srt thumbnail.jpg \
      [--qc qc/qc.json] [--meta title="..." --meta language=ar]

Writes <out>/<files>, checksums.sha256 (verify: cd <out> && sha256sum -c checksums.sha256) and manifest.json.
"""
import argparse
import hashlib
import json
import shutil
import subprocess
from datetime import datetime, timezone
from pathlib import Path


RESERVED_NAMES = frozenset({"checksums.sha256", "manifest.json"})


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


def media_facts(path):
    ffprobe_bin = ensure_ffprobe()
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
                str(path),
            ],
            capture_output=True,
            text=True,
        )
    except FileNotFoundError as exc:
        raise RuntimeError(
            "ffprobe not found on PATH: install FFmpeg/ffprobe to inspect media deliverables (e.g. apt install ffmpeg)"
        ) from exc
    if p.returncode:
        return None
    j = json.loads(p.stdout or "{}")
    return {"streams": j.get("streams"), "duration": j.get("format", {}).get("duration")} if j.get("streams") else None


def validate_package_files(files):
    """Validate deliverable inputs for existence, reserved-name conflicts, and basename collisions."""
    resolved = []
    seen_names = {}
    for f in files:
        src = Path(f)
        if not src.exists():
            raise FileNotFoundError(f"Deliverable file not found: {src}")
        if not src.is_file():
            raise ValueError(f"Deliverable path is not a regular file: {src}")
        name = src.name
        if name in RESERVED_NAMES:
            raise ValueError(f"Filename collision with reserved package metadata file: {name!r}")
        if name in seen_names:
            raise ValueError(
                f"Duplicate deliverable filename collision {name!r}: {seen_names[name]} and {src}"
            )
        seen_names[name] = src
        resolved.append(src)
    return resolved


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--files", nargs="+", required=True)
    ap.add_argument("--qc")
    ap.add_argument("--meta", action="append", default=[], help="key=value")
    a = ap.parse_args(argv)
    out = Path(a.out)
    if out.exists():
        raise SystemExit(f"{out} exists: use a new package name per version")
    try:
        sources = validate_package_files(a.files)
        ensure_ffprobe()
    except (ValueError, FileNotFoundError, RuntimeError) as exc:
        raise SystemExit(str(exc)) from exc
    out.mkdir(parents=True)
    entries = []
    for src in sources:
        dst = out / src.name
        if dst.exists():
            raise SystemExit(f"Output collision: {dst} already exists")
        shutil.copy2(src, dst)
        try:
            facts = media_facts(dst)
        except RuntimeError as exc:
            raise SystemExit(str(exc)) from exc
        entries.append({"name": src.name, "bytes": dst.stat().st_size, "sha256": sha256(dst), "media": facts})
    (out / "checksums.sha256").write_text("".join(f"{e['sha256']}  {e['name']}\n" for e in entries), encoding="utf-8")
    qc = json.loads(Path(a.qc).read_text(encoding="utf-8")) if a.qc and Path(a.qc).exists() else None
    manifest = {"created_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"), "files": entries,
                "qc_status": qc["status"] if qc else None, "qc_findings": qc["findings"] if qc else None,
                "meta": dict(m.split("=", 1) for m in a.meta)}
    (out / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"packaged {len(entries)} files -> {out} (qc: {manifest['qc_status']})")


if __name__ == "__main__":
    main()
