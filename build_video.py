#!/usr/bin/env python3
"""Unified build, captioning, assembly, and smoke-render CLI for the 14-chapter
institutional Arabic Manim pipeline.

Targets:
  python3 build_video.py --captions              # Arabic SRT + WebVTT (Netflix Arabic rules)
  python3 build_video.py --smoke                 # Fast 720p smoke stills for QC
  python3 build_video.py --preview               # 720p30 14-chapter assembly
  python3 build_video.py --master                # 4K60 14-chapter master assembly
  python3 build_video.py --chapter 1 --preview   # Single chapter render
"""
import argparse
import re
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent
SCRIPT_PATH = REPO_ROOT / "video" / "script-round36.txt"
DELIVER_DIR = REPO_ROOT / "deliver"
MEDIA_DIR = REPO_ROOT / "media"

CHAPTERS = [
    (1, "anim01_opening.py", "Chapter01", "الافتتاح: الوعد والقانون والضرائب"),
    (2, "anim02_promises.py", "Chapter02", "وعود المواطن: عراق باس، بوابة أور، صفر نقد"),
    (3, "anim03_cloud.py", "Chapter03", "السحابة العراقية: تطوير أم تكرار؟"),
    (4, "anim04_money.py", "Chapter04", "حسابات التجارة الإلكترونية وضرائب التطبيقات"),
    (5, "anim05_budget.py", "Chapter05", "المقارنة بموازنة الدولة الفعلية 2025"),
    (6, "anim06_origin.py", "Chapter06", "كيف ومتى وُلدت الوزارة؟ السيرة والروايتان"),
    (7, "anim07_boycott.py", "Chapter07", "جلسة التصويت والمقاطعة وكلفة التشكيلات"),
    (8, "anim08_structure.py", "Chapter08", "هيكل الوزارة وقرار 590 واختفاء العلوم والتكنولوجيا"),
    (9, "anim09_science.py", "Chapter09", "أزمة هيئة البحث العلمي والطعن بالمحكمة الاتحادية"),
    (10, "anim10_obstacles.py", "Chapter10", "عقبات الواقع وصراع الصلاحيات والسيادة الرقمية"),
    (11, "anim11_data.py", "Chapter11", "أمن البيانات الحساسة وغياب قانون حماية البيانات"),
    (12, "anim12_supporters.py", "Chapter12", "حجة مؤيدي الوزارة وحدودها العملية"),
    (13, "anim13_gtmi.py", "Chapter13", "مؤشر البنك الدولي GTMI 2025 ومقارنة السعودية والأردن"),
    (14, "anim14_tests.py", "Chapter14", "الاختبارات الثلاثة العملية والخلاصة"),
]

# Reuse Netflix Arabic timed-text rules from template/scripts/captions.py
sys.path.insert(0, str(REPO_ROOT / "template" / "scripts"))
import captions as cap_mod  # noqa: E402


def generate_captions(script_path=SCRIPT_PATH, out_dir=DELIVER_DIR, wps=2.35):
    """Build Arabic SRT and WebVTT captions from video/script-round36.txt
    strictly complying with Netflix Arabic Timed Text rules (<=42 CPL, <=2 lines,
    <=20 CPS, 0.833-7.0s duration, >=2-frame gap, no trailing function word)."""
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    raw = Path(script_path).read_text(encoding="utf-8")
    paragraphs = [p.strip() for p in raw.splitlines() if p.strip()]
    words = []
    t = 0.0
    for pi, para in enumerate(paragraphs):
        tokens = [tok for tok in re.split(r"\s+", para) if tok]
        for tok in tokens:
            # Duration proportional to character length so CPS stays comfortably below 20
            dur = max(0.32, len(tok) / 11.5, 1.0 / wps)
            words.append({"word": tok, "start": round(t, 3), "end": round(t + dur, 3)})
            t += dur + 0.04
        if pi < len(paragraphs) - 1:
            t += 0.65  # chapter/paragraph breathing pause

    cues = cap_mod.build_cues(words, max_cpl=42, max_cps=20.0)
    problems = cap_mod.validate(cues, max_cpl=42, max_cps=20.0)
    srt_path = out_dir / "captions.ar.srt"
    vtt_path = out_dir / "captions.ar.vtt"
    cap_mod.write_srt(cues, srt_path)
    cap_mod.write_vtt(cues, vtt_path)
    return srt_path, vtt_path, len(cues), problems


def _manim_quality_args(mode):
    if mode == "master":
        return ["-r", "3840,2160", "--fps", "60"]
    return ["-r", "1280,720", "--fps", "30"]


def render_chapter(chapter_num, mode="preview"):
    """Render a single animated chapter via Manim."""
    match = [c for c in CHAPTERS if c[0] == chapter_num]
    if not match:
        raise ValueError(f"Unknown chapter number: {chapter_num}")
    _, fname, cls_name, _title = match[0]
    cmd = [
        sys.executable, "-m", "manim", "render",
        *_manim_quality_args(mode),
        str(REPO_ROOT / fname), cls_name,
    ]
    print(f"[build_video] running: {' '.join(cmd)}")
    subprocess.run(cmd, cwd=str(REPO_ROOT), check=True)
    # Locate rendered mp4
    matches = sorted(MEDIA_DIR.rglob(f"{cls_name}.mp4"), key=lambda p: p.stat().st_mtime, reverse=True)
    if not matches:
        raise FileNotFoundError(f"Rendered video not found for {cls_name}")
    return matches[0]


def concat_chapters_crossfade(video_paths, out_path, xfade_dur=0.45):
    """Concatenate chapter MP4s with direct image-to-image crossfades (no black gaps)."""
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    if len(video_paths) == 1:
        subprocess.run(["ffmpeg", "-y", "-i", str(video_paths[0]), "-c", "copy", str(out_path)], check=True)
        return out_path

    # Probe durations
    durs = []
    for vp in video_paths:
        res = subprocess.run(
            ["ffprobe", "-v", "error", "-show_entries", "format=duration",
             "-of", "default=noprint_wrappers=1:nokey=1", str(vp)],
            capture_output=True, text=True, check=True,
        )
        durs.append(float(res.stdout.strip()))

    inputs = []
    for vp in video_paths:
        inputs.extend(["-i", str(vp)])

    filters = []
    cur_label = "[0:v]"
    offset = durs[0] - xfade_dur
    for i in range(1, len(video_paths)):
        next_label = f"[v{i}]" if i < len(video_paths) - 1 else "[vout]"
        filters.append(f"{cur_label}[{i}:v]xfade=transition=fade:duration={xfade_dur}:offset={max(0.0, offset):.3f}{next_label}")
        cur_label = next_label
        offset += durs[i] - xfade_dur

    cmd = [
        "ffmpeg", "-y", *inputs,
        "-filter_complex", ";".join(filters),
        "-map", "[vout]",
        "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "16",
        str(out_path),
    ]
    subprocess.run(cmd, check=True)
    return out_path


def render_smoke_stills(out_dir=Path("/tmp")):
    """Render fast 720p smoke-test stills from representative shots."""
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    targets = [
        ("shots01_opening.py", "S01Hook", "smoke_S01Hook.png"),
        ("shots01_opening.py", "S02NoLaw", "smoke_S02NoLaw.png"),
    ]
    produced = []
    for fname, cls_name, out_name in targets:
        cmd = [
            sys.executable, "-m", "manim", "render", "-s",
            "-r", "1280,720", "--format", "png",
            str(REPO_ROOT / fname), cls_name,
        ]
        subprocess.run(cmd, cwd=str(REPO_ROOT), check=True)
        imgs = sorted(MEDIA_DIR.rglob(f"{cls_name}*.png"), key=lambda p: p.stat().st_mtime, reverse=True)
        if not imgs:
            raise FileNotFoundError(f"Smoke PNG not found for {cls_name}")
        dest = out_dir / out_name
        dest.write_bytes(imgs[0].read_bytes())
        produced.append(dest)
    return produced


def main():
    import audio_master

    parser = argparse.ArgumentParser(description="Build & assemble the 14-chapter Manim video pipeline.")
    parser.add_argument("--captions", action="store_true", help="Generate Arabic SRT/WebVTT captions.")
    parser.add_argument("--short-captions", action="store_true", help="Generate vertical Shorts/Reels captions (<=28 CPL).")
    parser.add_argument("--align", metavar="WORDS_JSON", help="Align Iraqi voiceover word timestamps to script -> build/ledger.json.")
    parser.add_argument("--audio-duration", type=float, help="Optional audio duration (seconds) for --align.")
    parser.add_argument("--sfx-timeline", action="store_true", help="Generate default chapter-transition SFX timeline JSON.")
    parser.add_argument("--finalize", action="store_true", help="Loudness-normalize & mux voiceover + SFX onto rendered video.")
    parser.add_argument("--video", help="Input silent video for --finalize or --short.")
    parser.add_argument("--voice", help="Input Iraqi voiceover WAV/M4A for --finalize.")
    parser.add_argument("--music", help="Optional music bed for --finalize (auto-ducked under voice).")
    parser.add_argument("--timeline", help="Optional SFX timeline JSON for --finalize.")
    parser.add_argument("--standard", choices=["youtube", "short", "ebu", "atsc"], default="youtube", help="Loudness target.")
    parser.add_argument("--codec", choices=["h264", "prores"], default="h264", help="Master codec (h264 delivery or prores archive).")
    parser.add_argument("--out", help="Output path for --finalize or --short.")
    parser.add_argument("--short", action="store_true", help="Render 1080x1920 vertical Short/Reel from --video.")
    parser.add_argument("--smoke", action="store_true", help="Render smoke-test PNG stills to /tmp.")
    parser.add_argument("--preview", action="store_true", help="Render 720p30 preview video.")
    parser.add_argument("--master", action="store_true", help="Render 4K60 master video.")
    parser.add_argument("--chapter", type=int, help="Render only this chapter number (1..14).")
    args = parser.parse_args()

    if args.captions:
        srt, vtt, n_cues, problems = generate_captions()
        print(f"[build_video] captions: {n_cues} cues -> {srt.name}, {vtt.name} (violations={len(problems)})")
        if problems:
            for idx, msg in problems[:10]:
                print(f"  cue {idx}: {msg}")
            sys.exit(1)

    if args.short_captions:
        srt, vtt, n_cues, problems = audio_master.generate_short_captions()
        print(f"[build_video] short captions: {n_cues} cues -> {srt.name}, {vtt.name} (violations={len(problems)})")
        if problems:
            for idx, msg in problems[:10]:
                print(f"  cue {idx}: {msg}")
            sys.exit(1)

    if args.align:
        ledger, out_ledger = audio_master.align_voiceover_cues(
            args.align, audio_duration=args.audio_duration,
        )
        print(f"[build_video] aligned {len(ledger['sentences'])} sentences -> {out_ledger}")

    if args.sfx_timeline:
        default_events = [{"t": float(i * 60), "preset": "transition"} for i in range(1, len(CHAPTERS))]
        payload, out_tl = audio_master.build_sfx_timeline(default_events)
        print(f"[build_video] sfx timeline: {len(payload['sounds'])} cues -> {out_tl}")

    if args.smoke:
        paths = render_smoke_stills()
        print(f"[build_video] smoke stills: {', '.join(str(p) for p in paths)}")

    if args.preview or args.master:
        mode = "master" if args.master else "preview"
        if args.chapter:
            vp = render_chapter(args.chapter, mode=mode)
            print(f"[build_video] rendered chapter {args.chapter} ({mode}): {vp}")
        else:
            vids = [render_chapter(num, mode=mode) for num, *_ in CHAPTERS]
            out = DELIVER_DIR / f"ministry_digital_economy_{mode}.mp4"
            concat_chapters_crossfade(vids, out)
            print(f"[build_video] assembled 14 chapters ({mode}): {out}")

    if args.finalize:
        if not args.video or not args.voice or not args.out:
            parser.error("--finalize requires --video, --voice, and --out")
        out = audio_master.finalize_master(
            args.video, args.voice, args.out,
            timeline_path=args.timeline, music_path=args.music,
            standard=args.standard, codec=args.codec,
        )
        print(f"[build_video] finalized ({args.standard}/{args.codec}): {out}")

    if args.short:
        if not args.video:
            parser.error("--short requires --video")
        out = args.out or str(DELIVER_DIR / "ministry_digital_economy_short_1080x1920.mp4")
        srt_short = DELIVER_DIR / "captions_short.ar.srt"
        out_path = audio_master.render_vertical_short(
            args.video, out, subtitles_srt=srt_short if srt_short.exists() else None,
        )
        print(f"[build_video] vertical short (1080x1920): {out_path}")


if __name__ == "__main__":
    main()
