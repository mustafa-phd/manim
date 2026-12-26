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


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def media_facts(path):
    p = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=codec_name,codec_type,width,height,r_frame_rate,pix_fmt,sample_rate:format=duration",
                        "-of", "json", str(path)], capture_output=True, text=True)
    if p.returncode:
        return None
    j = json.loads(p.stdout or "{}")
    return {"streams": j.get("streams"), "duration": j.get("format", {}).get("duration")} if j.get("streams") else None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--files", nargs="+", required=True)
    ap.add_argument("--qc")
    ap.add_argument("--meta", action="append", default=[], help="key=value")
    a = ap.parse_args()
    out = Path(a.out)
    if out.exists():
        raise SystemExit(f"{out} exists: use a new package name per version")
    out.mkdir(parents=True)
    entries = []
    for f in a.files:
        src = Path(f)
        dst = out / src.name
        shutil.copy2(src, dst)
        entries.append({"name": src.name, "bytes": dst.stat().st_size, "sha256": sha256(dst), "media": media_facts(dst)})
    (out / "checksums.sha256").write_text("".join(f"{e['sha256']}  {e['name']}\n" for e in entries))
    qc = json.loads(Path(a.qc).read_text()) if a.qc and Path(a.qc).exists() else None
    manifest = {"created_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"), "files": entries,
                "qc_status": qc["status"] if qc else None, "qc_findings": qc["findings"] if qc else None,
                "meta": dict(m.split("=", 1) for m in a.meta)}
    (out / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=1))
    print(f"packaged {len(entries)} files -> {out} (qc: {manifest['qc_status']})")


if __name__ == "__main__":
    main()
