#!/usr/bin/env python3
"""Unified build, captioning, assembly, and smoke-render CLI for the 14-chapter
institutional Arabic Manim pipeline.

Targets:
  python3 build_video.py --captions              # Arabic SRT + WebVTT (Netflix Arabic rules)
  python3 build_video.py --smoke                 # Fast 720p smoke stills for modified shots only
  python3 build_video.py --smoke --shots S02NoLaw  # Smoke still for specific shot(s) only
  python3 build_video.py --smoke --all-smoke     # All default representative smoke stills
  python3 build_video.py --preview --modified-only # 720p30 preview for modified shots only
  python3 build_video.py --preview               # 720p30 14-chapter assembly
  python3 build_video.py --master                # 4K60 14-chapter master assembly
  python3 build_video.py --chapter 1 --preview   # Single chapter render
"""
import argparse
import ast
import re
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent
SCRIPT_PATH = REPO_ROOT / "video" / "script-round36.txt"
DELIVER_DIR = REPO_ROOT / "deliver"
MEDIA_DIR = REPO_ROOT / "media"

DEFAULT_SMOKE_TARGETS = [
    ("shots01_opening.py", "S01Hook", "smoke_S01Hook.png"),
    ("shots01_opening.py", "S02NoLaw", "smoke_S02NoLaw.png"),
    ("shots13_gtmi.py", "S105Engagement25", "smoke_S105Engagement25.png"),
]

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

import audio_master


def generate_captions(script_path=SCRIPT_PATH, out_dir=DELIVER_DIR, wps=2.35):
    """Build Arabic SRT and WebVTT captions from video/script-round36.txt
    strictly complying with Netflix Arabic Timed Text rules (<=42 CPL, <=2 lines,
    <=20 CPS, 0.833-7.0s duration, >=2-frame gap, no trailing function word)."""
    return audio_master.generate_captions_for_profile(
        script_path=script_path, out_dir=out_dir, stem="captions",
        max_cpl=42, max_cps=20.0, wps=wps, max_sec=None, para_pause=0.65,
    )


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


def discover_shot_classes(repo_root=REPO_ROOT):
    """Parse all shots*.py files via AST and index Scene subclasses by name and file.

    Returns:
        (by_name, by_file) where:
          by_name: dict[str, tuple[str, int, int]] -> {cls_name: (fname, start_line, end_line)}
          by_file: dict[str, list[tuple[str, int, int]]] -> {fname: [(cls_name, start_line, end_line), ...]}
    """
    root = Path(repo_root)
    by_name = {}
    by_file = {}
    for p in sorted(root.glob("shots*.py")):
        tree = ast.parse(p.read_text(encoding="utf-8"), filename=str(p))
        classes = []
        for node in tree.body:
            if not isinstance(node, ast.ClassDef):
                continue
            bases = [ast.unparse(b) for b in node.bases]
            if bases and not any("Scene" in b for b in bases):
                continue
            start_line = min([node.lineno] + [d.lineno for d in node.decorator_list])
            end_line = node.end_lineno or node.lineno
            classes.append((node.name, start_line, end_line))
            by_name[node.name] = (p.name, start_line, end_line)
        by_file[p.name] = classes
    return by_name, by_file


def parse_shot_list(shots):
    """Normalize a string or iterable of shot names (comma/whitespace-separated) into a unique list."""
    if not shots:
        return []
    items = [shots] if isinstance(shots, str) else list(shots)
    out = []
    seen = set()
    for item in items:
        for tok in re.split(r"[\s,]+", str(item).strip()):
            if tok and tok not in seen:
                seen.add(tok)
                out.append(tok)
    return out


_DIFF_HEADER_RE = re.compile(r"^\+\+\+\s+b/(.+)$")
_HUNK_HEADER_RE = re.compile(r"^@@\s+-\d+(?:,\d+)?\s+\+(\d+)(?:,(\d+))?\s+@@")


def parse_git_diff_modified_shots(diff_text, by_file):
    """Map unified-0 git diff hunks to the exact modified (filename, shot_class) pairs."""
    matched_set = set()
    module_wide_files = set()
    cur_file = None

    for line in diff_text.splitlines():
        if line.startswith("+++ "):
            m = _DIFF_HEADER_RE.match(line)
            fname = m.group(1).strip() if m else None
            cur_file = fname if fname in by_file else None
            continue
        if cur_file is None:
            continue
        hm = _HUNK_HEADER_RE.match(line)
        if not hm:
            continue
        new_start = int(hm.group(1))
        new_count = int(hm.group(2)) if hm.group(2) is not None else 1
        changed_lines = [max(1, new_start)] if new_count == 0 else range(new_start, new_start + new_count)
        classes = by_file[cur_file]
        for lineno in changed_lines:
            hit_class = False
            for cls_name, start_line, end_line in classes:
                if start_line <= lineno <= end_line:
                    matched_set.add((cur_file, cls_name))
                    hit_class = True
            if not hit_class:
                module_wide_files.add(cur_file)

    for fname in module_wide_files:
        for cls_name, _, _ in by_file.get(fname, []):
            matched_set.add((fname, cls_name))

    ordered = []
    for fname, classes in by_file.items():
        for cls_name, _, _ in classes:
            if (fname, cls_name) in matched_set:
                ordered.append((fname, cls_name))
    return ordered


def _git_run(args, repo_root=REPO_ROOT):
    res = subprocess.run(
        ["git", *args],
        cwd=str(repo_root),
        capture_output=True,
        text=True,
    )
    return res.returncode, res.stdout


def detect_modified_shots(base_ref=None, repo_root=REPO_ROOT):
    """Detect shots*.py Scene subclasses modified in git diff (working tree or branch).

    When base_ref is omitted:
      1. Inspects working-tree/staged changes against HEAD + untracked shots*.py files.
      2. If working tree has no shots*.py edits, inspects commits on HEAD since merge-base
         with origin/main (or main).
    """
    _, by_file = discover_shot_classes(repo_root=repo_root)
    matched = []
    seen = set()

    def _add(pairs):
        for pair in pairs:
            if pair not in seen:
                seen.add(pair)
                matched.append(pair)

    # Untracked shots*.py files count as modified
    rc_untracked, out_untracked = _git_run(
        ["ls-files", "--others", "--exclude-standard", "--", "shots*.py"],
        repo_root=repo_root,
    )
    if rc_untracked == 0:
        for rel in out_untracked.splitlines():
            fname = rel.strip()
            if fname in by_file:
                _add([(fname, cls_name) for cls_name, _, _ in by_file[fname]])

    if base_ref:
        rc, diff_out = _git_run(
            ["diff", "--unified=0", base_ref, "--", "shots*.py"],
            repo_root=repo_root,
        )
        if rc == 0 and diff_out:
            _add(parse_git_diff_modified_shots(diff_out, by_file))
        return matched

    # 1. Working tree & staged changes vs HEAD
    rc, diff_wt = _git_run(["diff", "--unified=0", "HEAD", "--", "shots*.py"], repo_root=repo_root)
    if rc == 0 and diff_wt:
        _add(parse_git_diff_modified_shots(diff_wt, by_file))
    if matched:
        return matched

    # 2. Clean working tree -> compare committed branch changes against base branch merge-base
    rc_head, head_sha = _git_run(["rev-parse", "HEAD"], repo_root=repo_root)
    head_sha = head_sha.strip()
    if rc_head != 0 or not head_sha:
        return matched

    for candidate in ("origin/main", "main"):
        rc_mb, mb_out = _git_run(["merge-base", "HEAD", candidate], repo_root=repo_root)
        mb_sha = mb_out.strip()
        if rc_mb == 0 and mb_sha:
            if mb_sha != head_sha:
                rc_br, diff_br = _git_run(
                    ["diff", "--unified=0", f"{mb_sha}..HEAD", "--", "shots*.py"],
                    repo_root=repo_root,
                )
                if rc_br == 0 and diff_br:
                    _add(parse_git_diff_modified_shots(diff_br, by_file))
            break
    return matched


def resolve_smoke_targets(shots=None, modified_only=True, base_ref=None, repo_root=REPO_ROOT):
    """Resolve smoke-render targets respecting explicit --shots or --modified-only git-diff filtering."""
    shot_names = parse_shot_list(shots)
    if shot_names:
        by_name, _ = discover_shot_classes(repo_root=repo_root)
        unknown = [s for s in shot_names if s not in by_name]
        if unknown:
            raise ValueError(f"Unknown shot class(es): {', '.join(unknown)}")
        return [(by_name[s][0], s, f"smoke_{s}.png") for s in shot_names]

    if modified_only:
        mod_shots = detect_modified_shots(base_ref=base_ref, repo_root=repo_root)
        return [(fname, cls_name, f"smoke_{cls_name}.png") for fname, cls_name in mod_shots]

    return list(DEFAULT_SMOKE_TARGETS)


def render_shot(shot_name, mode="preview"):
    """Render a single shot Scene via Manim without rendering untouched shots."""
    by_name, _ = discover_shot_classes()
    if shot_name not in by_name:
        raise ValueError(f"Unknown shot class: {shot_name}")
    fname, _, _ = by_name[shot_name]
    cmd = [
        sys.executable, "-m", "manim", "render",
        *_manim_quality_args(mode),
        str(REPO_ROOT / fname), shot_name,
    ]
    print(f"[build_video] running: {' '.join(cmd)}")
    subprocess.run(cmd, cwd=str(REPO_ROOT), check=True)
    matches = sorted(MEDIA_DIR.rglob(f"{shot_name}.mp4"), key=lambda p: p.stat().st_mtime, reverse=True)
    if not matches:
        raise FileNotFoundError(f"Rendered video not found for {shot_name}")
    return matches[0]


def render_smoke_stills(out_dir=Path("/tmp"), shots=None, modified_only=True, base_ref=None):
    """Render fast 720p smoke-test stills.

    By default (modified_only=True), renders ONLY shots modified in git diff and skips
    untouched shots. Pass explicit `shots` to render only specific shot class(es), or
    `modified_only=False` to render all DEFAULT_SMOKE_TARGETS.
    """
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    targets = resolve_smoke_targets(shots=shots, modified_only=modified_only, base_ref=base_ref)
    if not targets:
        print("[build_video] No modified shots detected; skipping untouched smoke renders.")
        return []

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
    parser.add_argument("--smoke", action="store_true", help="Render smoke-test PNG stills to /tmp (modified shots only by default).")
    parser.add_argument("--shots", action="append", help="Render ONLY specified shot class(es) (comma-separated or repeated).")
    parser.add_argument("--modified-only", action="store_true", help="Render ONLY shots modified in git diff (default for --smoke; also filters --preview).")
    parser.add_argument("--all-smoke", action="store_true", help="Render all default smoke stills even if unmodified.")
    parser.add_argument("--base-ref", help="Optional git ref (e.g. HEAD, origin/main, HEAD~1) for modified-shot detection.")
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
        paths = render_smoke_stills(
            shots=args.shots,
            modified_only=not args.all_smoke,
            base_ref=args.base_ref,
        )
        if paths:
            print(f"[build_video] smoke stills: {', '.join(str(p) for p in paths)}")

    if args.preview or args.master:
        mode = "master" if args.master else "preview"
        explicit_shots = parse_shot_list(args.shots)
        if explicit_shots:
            vids = [render_shot(s, mode=mode) for s in explicit_shots]
            print(f"[build_video] rendered shots ({mode}): {', '.join(str(v) for v in vids)}")
        elif args.modified_only:
            mod_shots = detect_modified_shots(base_ref=args.base_ref)
            if not mod_shots:
                print(f"[build_video] No modified shots detected; skipping untouched {mode} renders.")
            else:
                vids = [render_shot(cls_name, mode=mode) for _, cls_name in mod_shots]
                print(f"[build_video] rendered modified shots ({mode}): {', '.join(str(v) for v in vids)}")
        elif args.chapter:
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
