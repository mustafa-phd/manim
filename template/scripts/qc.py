#!/usr/bin/env python3
"""Automated media QC for a finished video. Needs ffmpeg, ffprobe, numpy (stdlib otherwise).

  python qc.py final.mp4 [--standard youtube|ebu|atsc|short] [--timeline Scene.timeline.json]
                         [--frames frames/] [--json qc.json] [--report QC_REPORT.md]

Checks: stream facts and colour tags, MP4 edit list / fast start, A/V length, loudness + true peak
(EBU R 128 / ATSC A/85 / web presets), black frames, long freezes, long silences, flash screening
(WCAG 2.2 SC 2.3.1 heuristic), plus the layout-lint issues and late cues recorded by SyncedScene.
Optionally extracts 1 frame per second at full resolution for the visual audit.
Exit code 1 when any FAIL is found. WARN items need a human decision. The flash check is a screening
tool, not a certification (it samples at 12 fps and ignores red flashes).
"""
import argparse
import json
import math
import re
import subprocess
import sys
from fractions import Fraction
from pathlib import Path

from mp4_atoms import inspect_mp4

STANDARDS = {  # name: (integrated LUFS, true-peak ceiling dBTP, tolerance LU)
    "youtube": (-14.0, -1.0, 1.0),   # web / YouTube playback normalisation (~ -14 LUFS)
    "ebu": (-23.0, -1.0, 0.5),       # EBU R 128 programmes
    "atsc": (-24.0, -2.0, 2.0),      # ATSC A/85 (US broadcast)
    "short": (-16.0, -1.0, 1.0),     # ITU-R BS.2434 short-form recommendation
}


def run(cmd, check=True):
    p = subprocess.run([str(c) for c in cmd], capture_output=True, text=True)
    if check and p.returncode:
        sys.exit(f"FAILED: {' '.join(map(str, cmd))}\n{p.stderr[-1500:]}")
    return p


def probe(path):
    out = run(["ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", path]).stdout
    j = json.loads(out)
    v = next((s for s in j["streams"] if s["codec_type"] == "video"), {})
    a = next((s for s in j["streams"] if s["codec_type"] == "audio"), {})
    return j["format"], v, a


def loudness(path):
    err = run(["ffmpeg", "-hide_banner", "-nostats", "-i", path, "-map", "0:a:0", "-af", "ebur128=peak=true",
               "-f", "null", "-"]).stderr
    tail = err[err.rfind("Summary:"):]
    g = lambda pat: float(re.search(pat, tail).group(1))  # noqa: E731
    num = r"(-?[\d.]+|-?inf)"                      # silence prints -inf
    return {"lufs": g(r"I:\s+" + num + r" LUFS"), "lra": g(r"LRA:\s+" + num + r" LU"), "true_peak": g(r"Peak:\s+" + num + r" dBFS")}


def detectors(path, black_d, freeze_d, silence_d, total):
    err = run(["ffmpeg", "-hide_banner", "-nostats", "-i", path,
               "-vf", f"scale=640:-2,blackdetect=d={black_d}:pix_th=0.07:pic_th=1.0,freezedetect=n=-80dB:d={freeze_d}",
               "-af", f"silencedetect=n=-50dB:d={silence_d}", "-f", "null", "-"]).stderr
    black = [{"start": float(a), "end": float(b), "duration": float(c)} for a, b, c in
             re.findall(r"black_start:([\d.]+) black_end:([\d.]+) black_duration:([\d.]+)", err)]
    f_start = [float(x) for x in re.findall(r"freeze_start: ([\d.]+)", err)]
    f_dur = [float(x) for x in re.findall(r"freeze_duration: ([\d.]+)", err)]
    if len(f_start) > len(f_dur):                      # a freeze that lasts until the end prints no duration
        f_dur.append(total - f_start[-1])
    freeze = [{"start": s, "duration": d} for s, d in zip(f_start, f_dur)]
    s_start = [float(x) for x in re.findall(r"silence_start: (-?[\d.]+)", err)]
    s_dur = [float(x) for x in re.findall(r"silence_duration: ([\d.]+)", err)]
    silence = [{"start": s, "duration": d} for s, d in zip(s_start, s_dur)]
    return black, freeze, silence


def flash_screen(path, sample_fps=12, max_transitions_per_s=6):
    """Heuristic of WCAG 2.2 SC 2.3.1 general flash: opposing relative-luminance changes >= 0.10 (darker
    state < 0.80) over >= 2.8 % of the picture (25 % of a 10-degree field, about 1/9 of the screen)."""
    import numpy as np

    p = subprocess.Popen(["ffmpeg", "-v", "error", "-i", str(path), "-vf", f"fps={sample_fps},scale=160:90,format=gray",
                          "-f", "rawvideo", "-pix_fmt", "gray", "-"], stdout=subprocess.PIPE)
    size, prev, signs = 160 * 90, None, []
    while True:
        buf = p.stdout.read(size)
        if len(buf) < size:
            break
        v = np.frombuffer(buf, np.uint8).astype(np.float64) / 255
        lin = np.where(v <= 0.04045, v / 12.92, ((v + 0.055) / 1.055) ** 2.4)
        if prev is not None:
            d = lin - prev
            darker = np.minimum(lin, prev)
            hit = (np.abs(d) >= 0.10) & (darker < 0.80)
            if hit.mean() >= 0.028:
                signs.append(1 if d[hit].mean() > 0 else -1)
            else:
                signs.append(0)
        else:
            signs.append(0)
        prev = lin
    p.wait()
    worst, worst_t = 0, 0.0
    for i in range(len(signs)):
        win = signs[i:i + sample_fps]            # one second of samples
        seq = [s for s in win if s]
        alternations = sum(1 for a, b in zip(seq, seq[1:]) if a != b) + (1 if seq else 0)
        if alternations > worst:
            worst, worst_t = alternations, i / sample_fps
    return {"max_transitions_in_1s": worst, "at": round(worst_t, 2), "limit": max_transitions_per_s,
            "pass": worst <= max_transitions_per_s}


def opening_frame_uniform(path):
    """True when frame 0 is one flat colour (an empty opening). Brand marks or background motion make it non-uniform."""
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), "-frames:v", "1", "-vf", "scale=160:90,format=gray",
                          "-f", "rawvideo", "-pix_fmt", "gray", "-"], capture_output=True).stdout
    if len(raw) != 160 * 90:
        return False
    mean = sum(raw) / len(raw)
    var = sum((b - mean) ** 2 for b in raw) / len(raw)
    return math.sqrt(var) < 1.0


def mp4_facts(path):
    """Inspect MP4/MOV container atoms via streaming seeks (O(1) memory, safe for multi-GB 4K60 files)."""
    atoms = inspect_mp4(path)
    return {"edit_list": atoms["edit_list"], "fast_start": atoms["fast_start"]}


def evaluate_loudness(ld, standard):
    """Evaluate integrated loudness and strict true-peak ceiling against STANDARDS[standard]."""
    lufs_t, tp_t, tol = STANDARDS[standard]
    issues = []
    if abs(ld["lufs"] - lufs_t) > tol:
        issues.append(("FAIL", f"integrated loudness {ld['lufs']} LUFS, target {lufs_t} +-{tol} ({standard})"))
    if ld["true_peak"] > tp_t:
        issues.append(("FAIL", f"true peak {ld['true_peak']} dBTP exceeds ceiling {tp_t} dBTP"))
    return issues


def evaluate_timeline(tl):
    """Evaluate SyncedScene timeline report: layout lint issues and late cues are hard FAILs."""
    issues = []
    for it in tl.get("layout_issues", []):
        issues.append(("FAIL", f"layout lint {it['kind']} at {it['time']}s: {it['detail']}"))
    for late in tl.get("late_cues", []):
        issues.append(("FAIL", f"late cue {late}"))
    return issues


def extract_frames(path, out_dir):
    Path(out_dir).mkdir(parents=True, exist_ok=True)
    run(["ffmpeg", "-v", "error", "-y", "-i", path, "-vf", "fps=1", "-q:v", "2", str(Path(out_dir) / "%05d.jpg")])
    return len(list(Path(out_dir).glob("*.jpg")))


def main():
    a = argparse.ArgumentParser()
    a.add_argument("file")
    a.add_argument("--standard", choices=STANDARDS, default="youtube")
    a.add_argument("--timeline", help="*.timeline.json from SyncedScene")
    a.add_argument("--frames", help="directory for 1 frame/s full-resolution JPEGs")
    a.add_argument("--json", default="qc.json")
    a.add_argument("--report", default="QC_REPORT.md")
    a.add_argument("--black", type=float, default=0.5, help="min black duration (s)")
    a.add_argument("--freeze", type=float, default=6.0, help="min freeze duration to report (s)")
    a.add_argument("--silence", type=float, default=2.0, help="min silence duration to report (s)")
    a = a.parse_args()

    fmt, v, au = probe(a.file)
    fps = Fraction(v["r_frame_rate"]) if v else Fraction(30)
    frame = float(1 / fps)
    vdur = float(v.get("duration") or fmt["duration"])
    adur = float(au.get("duration") or fmt["duration"]) if au else 0.0
    lufs_t, tp_t, tol = STANDARDS[a.standard]
    findings = []                       # (level, text)

    def add(level, text):
        findings.append((level, text))

    facts = {"container": fmt["format_name"], "duration_s": round(float(fmt["duration"]), 3), "size_mb": round(int(fmt["size"]) / 1e6, 1),
             "bitrate_mbps": round(int(fmt["bit_rate"]) / 1e6, 2), "video": f'{v.get("codec_name")} {v.get("profile", "")} {v.get("pix_fmt")} {v.get("width")}x{v.get("height")} @ {float(fps):g} fps',
             "color": f'{v.get("color_space")}/{v.get("color_primaries")}/{v.get("color_transfer")}/{v.get("color_range")}',
             "audio": f'{au.get("codec_name")} {au.get("sample_rate")} Hz {au.get("channels")} ch' if au else "none"}
    if (v.get("color_space"), v.get("color_primaries"), v.get("color_transfer")) != ("bt709",) * 3:
        add("WARN", f"colour tags are {facts['color']}: players will guess BT.709 (run finalize.py colour conversion)")
    if not au:
        add("FAIL", "no audio stream")
    if au and au.get("sample_rate") != "48000":
        add("WARN", f"audio sample rate {au.get('sample_rate')} Hz (use 48 kHz)")
    if abs(vdur - adur) > 2 * frame and au:
        add("FAIL", f"video {vdur:.3f}s vs audio {adur:.3f}s differ by more than 2 frames")
    if str(a.file).lower().endswith((".mp4", ".mov")):
        m = mp4_facts(a.file)
        facts.update(m)
        if m["edit_list"]:
            add("WARN", "edit list present (YouTube: edit lists can break processing / A/V sync)")
        if not m["fast_start"] and str(a.file).lower().endswith(".mp4"):
            add("WARN", "moov atom is not before mdat (no fast start)")

    ld = loudness(a.file) if au else {}
    if ld:
        facts["loudness"] = ld
        for level, text in evaluate_loudness(ld, a.standard):
            add(level, text)

    black, freeze, silence = detectors(a.file, a.black, a.freeze, a.silence, float(fmt["duration"]))
    if opening_frame_uniform(a.file):
        add("FAIL", "frame 0 is a uniform colour: the video must open already showing content (persistent brand mark or moving background)")
    for b in black:
        add("FAIL" if b["start"] <= 0.1 else "WARN", f"black picture {b['start']:.2f}-{b['end']:.2f}s ({b['duration']:.2f}s)" + (" at frame 0: never open with a black frame" if b["start"] <= 0.1 else ""))
    for f in freeze:
        add("WARN", f"frozen picture from {f['start']:.2f}s for {f['duration']:.1f}s (retention risk if unintended)")
    inner = [s for s in silence if s["start"] > 0.5 and s["start"] + s["duration"] < float(fmt["duration"]) - 0.5]
    for s in inner:
        add("WARN", f"silence {s['start']:.2f}s for {s['duration']:.1f}s inside the programme")

    fl = flash_screen(a.file)
    facts["flash_screen"] = fl
    if not fl["pass"]:
        add("FAIL", f"flash screening: {fl['max_transitions_in_1s']} luminance reversals within 1 s near {fl['at']}s (limit {fl['limit']}; WCAG 2.3.1)")

    if a.timeline and Path(a.timeline).exists():
        tl = json.loads(Path(a.timeline).read_text(encoding="utf-8"))
        for level, text in evaluate_timeline(tl):
            add(level, text)

    if a.frames:
        facts["frames_extracted"] = extract_frames(a.file, a.frames)

    status = "FAIL" if any(l == "FAIL" for l, _ in findings) else ("WARN" if findings else "PASS")
    result = {"file": str(a.file), "standard": a.standard, "status": status, "facts": facts,
              "findings": [{"level": l, "text": t} for l, t in findings]}
    Path(a.json).write_text(json.dumps(result, ensure_ascii=False, indent=1))
    lines = [f"# QC report: {Path(a.file).name}", "", f"**Status: {status}**  (standard: {a.standard})", "", "## Facts"]
    lines += [f"- {k}: {val}" for k, val in facts.items()]
    lines += ["", "## Findings"] + ([f"- **{l}** {t}" for l, t in findings] or ["- none"])
    lines += ["", "Visual audit still required: view 1 frame/s at full resolution (`--frames`)."]
    Path(a.report).write_text("\n".join(lines) + "\n")
    print(json.dumps({"status": status, "findings": result["findings"]}, ensure_ascii=False, indent=1))
    sys.exit(1 if status == "FAIL" else 0)


if __name__ == "__main__":
    main()
