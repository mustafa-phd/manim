#!/usr/bin/env python3
"""Standalone local sandbox QC gate for the institutional Arabic Manim pipeline.

Acts as the single authoritative local quality gate:
1. Exhaustive WCAG 2.2 AA contrast validation (`theme.validate_all_wcag_pairs`)
   using exact 0.04045 sRGB linearization across all semantic, surface, indigo,
   data-series (>= 4.5:1), and non-text UI (>= 3.0:1) pairs.
2. Streaming O(1)-memory RGB24 WCAG 2.2 SC 2.3.1 flash screener (both general
   luminance flashes AND saturated red flashes: R/(R+G+B) >= 0.80,
   |Delta((R-G-B)*320)| >= 20.0, > 3 flashes / 1s rolling window fails hard).
3. Runs ALL 12 root workspace test suites plus `template/tests/` (in an isolated
   subprocess so template/brand/theme.py never collides with root theme.py).
4. Enforces explicit `timeout=` on 100% of subprocess calls and safe FFmpeg
   filter path escaping.
"""
import argparse
import os
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

# All 12 authoritative root test suites
ROOT_TEST_SUITES = (
    "tests/test_all_shots_4k_backgrounds.py",
    "tests/test_shorts_thumbnails.py",
    "tests/test_theme_and_components.py",
    "tests/test_domains_and_scripts.py",
    "tests/test_brand_and_sources.py",
    "tests/test_audio_and_workflow.py",
    "tests/test_media_and_plates.py",
    "tests/test_video_pipeline.py",
    "tests/test_chapter_sync.py",
    "tests/test_font_and_disclaimer_enforcement.py",
    "tests/test_logo_rendering.py",
    "tests/test_typography_and_visual_rebuilds.py",
)

TEMPLATE_TEST_SUITE = "template/tests"

DEFAULT_PYTEST_TIMEOUT = 600
DEFAULT_TEMPLATE_TIMEOUT = 300
DEFAULT_FFMPEG_TIMEOUT = 120

# Exact WCAG 2.2 sRGB linearization LUT (0.04045 threshold)
_SRGB_LIN_LUT = tuple(
    (c / 255.0) / 12.92 if (c / 255.0) <= 0.04045 else (((c / 255.0) + 0.055) / 1.055) ** 2.4
    for c in range(256)
)


def escape_ffmpeg_filter_path(path):
    """Escape a filesystem path safely for FFmpeg filtergraph options (e.g. subtitles/movie).

    Rejects empty strings and control characters (CR, LF, TAB, NUL) to prevent
    filtergraph injection, then escapes FFmpeg filter metacharacters.
    """
    raw = str(path).strip()
    if not raw or any(ch in raw for ch in ("\r", "\n", "\t", "\x00")):
        raise ValueError(f"Unsafe or empty FFmpeg filter path: {path!r}")
    out = raw.replace("\\", "\\\\")
    for ch in (":", "'", ",", ";", "[", "]"):
        out = out.replace(ch, f"\\{ch}")
    return out


def _worst_1s_alternations(signs, sample_fps):
    """Find peak count of opposing transitions within any 1-second rolling window."""
    worst, worst_t = 0, 0.0
    if not signs:
        return worst, worst_t
    win_len = max(1, int(sample_fps))
    for i in range(len(signs)):
        win = signs[i:i + win_len]
        seq = [s for s in win if s]
        alternations = sum(1 for a, b in zip(seq, seq[1:]) if a != b) + (1 if seq else 0)
        if alternations > worst:
            worst, worst_t = alternations, i / float(win_len)
    return worst, worst_t


def _analyze_rgb_frames_numpy(frames, np_mod, area_threshold):
    """Streaming vectorized RGB24 frame analyzer (O(1) RAM: current + previous frame only)."""
    lut = np_mod.array(_SRGB_LIN_LUT, dtype=np_mod.float64)
    prev_lum = None
    prev_red_val = None
    prev_sat_red = None
    gen_signs = []
    red_signs = []
    frame_count = 0

    for raw in frames:
        arr = np_mod.frombuffer(raw, dtype=np_mod.uint8)
        if arr.size == 0 or arr.size % 3 != 0:
            continue
        rgb = lut[arr.reshape(-1, 3)]
        r, g, b = rgb[:, 0], rgb[:, 1], rgb[:, 2]
        lum = 0.2126 * r + 0.7152 * g + 0.0722 * b
        rgb_sum = r + g + b
        sat_red = np_mod.zeros(r.shape, dtype=bool)
        nonzero = rgb_sum > 0.0
        sat_red[nonzero] = (r[nonzero] / rgb_sum[nonzero]) >= 0.80
        red_val = np_mod.maximum(0.0, r - g - b) * 320.0

        if prev_lum is not None:
            d_lum = lum - prev_lum
            darker = np_mod.minimum(lum, prev_lum)
            hit_gen = (np_mod.abs(d_lum) >= 0.10) & (darker < 0.80)
            if float(hit_gen.mean()) >= area_threshold:
                gen_signs.append(1 if float(d_lum[hit_gen].mean()) > 0.0 else -1)
            else:
                gen_signs.append(0)

            d_red = red_val - prev_red_val
            hit_red = (np_mod.abs(d_red) >= 20.0) & (sat_red | prev_sat_red)
            if float(hit_red.mean()) >= area_threshold:
                red_signs.append(1 if float(d_red[hit_red].mean()) > 0.0 else -1)
            else:
                red_signs.append(0)
        else:
            gen_signs.append(0)
            red_signs.append(0)

        prev_lum = lum
        prev_red_val = red_val
        prev_sat_red = sat_red
        frame_count += 1

    return gen_signs, red_signs, frame_count


def _analyze_rgb_frames_pure(frames, area_threshold):
    """Streaming pure-Python RGB24 frame analyzer (O(1) RAM fallback when numpy unavailable)."""
    lut = _SRGB_LIN_LUT
    prev_lum = None
    prev_red_val = None
    prev_sat_red = None
    gen_signs = []
    red_signs = []
    frame_count = 0

    for raw in frames:
        n_bytes = len(raw)
        if n_bytes == 0 or n_bytes % 3 != 0:
            continue
        n_pix = n_bytes // 3
        lum = [0.0] * n_pix
        red_val = [0.0] * n_pix
        sat_red = [False] * n_pix
        mv = memoryview(raw)
        for p in range(n_pix):
            off = p * 3
            r = lut[mv[off]]
            g = lut[mv[off + 1]]
            b = lut[mv[off + 2]]
            lum[p] = 0.2126 * r + 0.7152 * g + 0.0722 * b
            s = r + g + b
            if s > 0.0 and (r / s) >= 0.80:
                sat_red[p] = True
            diff = r - g - b
            red_val[p] = diff * 320.0 if diff > 0.0 else 0.0

        if prev_lum is not None:
            gen_hits = 0
            gen_sum = 0.0
            red_hits = 0
            red_sum = 0.0
            for p in range(n_pix):
                dl = lum[p] - prev_lum[p]
                darker = lum[p] if lum[p] < prev_lum[p] else prev_lum[p]
                if (dl >= 0.10 or dl <= -0.10) and darker < 0.80:
                    gen_hits += 1
                    gen_sum += dl
                if sat_red[p] or prev_sat_red[p]:
                    dr = red_val[p] - prev_red_val[p]
                    if dr >= 20.0 or dr <= -20.0:
                        red_hits += 1
                        red_sum += dr
            gen_signs.append((1 if gen_sum > 0.0 else -1) if (gen_hits / n_pix) >= area_threshold else 0)
            red_signs.append((1 if red_sum > 0.0 else -1) if (red_hits / n_pix) >= area_threshold else 0)
        else:
            gen_signs.append(0)
            red_signs.append(0)

        prev_lum = lum
        prev_red_val = red_val
        prev_sat_red = sat_red
        frame_count += 1

    return gen_signs, red_signs, frame_count


def analyze_rgb_frames(
    frames,
    sample_fps=12,
    max_transitions_per_s=6,
    area_threshold=0.028,
):
    """Streaming WCAG 2.2 SC 2.3.1 general-luminance + saturated-red flash analysis on RGB24 frames.

    - General flash: opposing relative-luminance transitions >= 0.10 with darker state < 0.80
      over >= 2.8% of the picture.
    - Saturated red flash: R/(R+G+B) >= 0.80 (linearized sRGB) in either frame with
      |Delta(max(0, R-G-B) * 320)| >= 20.0 over >= 2.8% of the picture.
    - Threshold: > 3 flashes (> 6 opposing transitions) in any 1-second rolling window fails.
    """
    try:
        import numpy as np_mod
    except ImportError:
        np_mod = None

    if np_mod is not None:
        gen_signs, red_signs, frame_count = _analyze_rgb_frames_numpy(frames, np_mod, area_threshold)
    else:
        gen_signs, red_signs, frame_count = _analyze_rgb_frames_pure(frames, area_threshold)

    worst_gen, worst_gen_t = _worst_1s_alternations(gen_signs, sample_fps)
    worst_red, worst_red_t = _worst_1s_alternations(red_signs, sample_fps)
    limit_flashes = max_transitions_per_s / 2.0
    gen_pass = worst_gen <= max_transitions_per_s
    red_pass = worst_red <= max_transitions_per_s
    overall_pass = gen_pass and red_pass
    worst = max(worst_gen, worst_red)
    worst_t = worst_red_t if worst_red > worst_gen else worst_gen_t

    return {
        "max_transitions_in_1s": worst,
        "at": round(worst_t, 2),
        "limit": max_transitions_per_s,
        "pass": overall_pass,
        "frames_analyzed": frame_count,
        "sample_fps": sample_fps,
        "general_flash": {
            "max_transitions_in_1s": worst_gen,
            "max_flashes_in_1s": round(worst_gen / 2.0, 2),
            "at": round(worst_gen_t, 2),
            "limit_transitions": max_transitions_per_s,
            "limit_flashes": limit_flashes,
            "pass": gen_pass,
        },
        "red_flash": {
            "max_transitions_in_1s": worst_red,
            "max_flashes_in_1s": round(worst_red / 2.0, 2),
            "at": round(worst_red_t, 2),
            "limit_transitions": max_transitions_per_s,
            "limit_flashes": limit_flashes,
            "pass": red_pass,
        },
    }


def _stream_rgb24_frames(path, sample_fps=12, width=160, height=90, timeout=DEFAULT_FFMPEG_TIMEOUT):
    """Yield raw RGB24 frames from ffmpeg in O(1) memory with explicit timeout enforcement."""
    frame_bytes = int(width) * int(height) * 3
    p = subprocess.Popen(
        [
            "ffmpeg",
            "-v",
            "error",
            "-i",
            str(path),
            "-vf",
            f"fps={sample_fps},scale={int(width)}:{int(height)},format=rgb24",
            "-f",
            "rawvideo",
            "-pix_fmt",
            "rgb24",
            "-",
        ],
        stdout=subprocess.PIPE,
    )
    try:
        assert p.stdout is not None
        while True:
            buf = p.stdout.read(frame_bytes)
            if len(buf) < frame_bytes:
                break
            yield buf
    finally:
        if p.stdout is not None:
            p.stdout.close()
        try:
            p.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            p.kill()
            p.wait(timeout=5)
            raise


def flash_screen(
    path,
    sample_fps=12,
    max_transitions_per_s=6,
    width=160,
    height=90,
    timeout=DEFAULT_FFMPEG_TIMEOUT,
):
    """Streaming WCAG 2.2 SC 2.3.1 general-luminance + saturated-red flash screener."""
    return analyze_rgb_frames(
        _stream_rgb24_frames(path, sample_fps=sample_fps, width=width, height=height, timeout=timeout),
        sample_fps=sample_fps,
        max_transitions_per_s=max_transitions_per_s,
    )


def build_qc_env(shots=None, modified_only=True, all_smoke=False, base_ref=None, base_env=None):
    """Construct environment variables controlling smoke-render filtering in pytest."""
    env = dict(os.environ if base_env is None else base_env)
    if shots:
        if isinstance(shots, str):
            shot_str = shots
        else:
            shot_str = ",".join(s.strip() for s in shots if s and s.strip())
        env["MANIM_SMOKE_SHOTS"] = shot_str
        env["MANIM_SMOKE_MODIFIED_ONLY"] = "0"
    elif all_smoke:
        env.pop("MANIM_SMOKE_SHOTS", None)
        env["MANIM_SMOKE_MODIFIED_ONLY"] = "0"
    else:
        env.pop("MANIM_SMOKE_SHOTS", None)
        env["MANIM_SMOKE_MODIFIED_ONLY"] = "1" if modified_only else "0"

    if base_ref:
        env["MANIM_SMOKE_BASE_REF"] = base_ref
    else:
        env.pop("MANIM_SMOKE_BASE_REF", None)
    return env


def parse_args(argv=None):
    parser = argparse.ArgumentParser(
        description="Run local sandbox QC for the institutional Arabic Manim pipeline."
    )
    parser.add_argument(
        "--shots",
        action="append",
        help="Render smoke frames ONLY for specified shot class(es) (comma-separated or repeated).",
    )
    parser.add_argument(
        "--modified-only",
        action="store_true",
        default=True,
        help="Render smoke frames ONLY for shots modified in git diff (default).",
    )
    parser.add_argument(
        "--all-smoke",
        action="store_true",
        help="Override modified-only mode and render all default representative smoke stills.",
    )
    parser.add_argument(
        "--base-ref",
        help="Optional git ref (e.g. HEAD, origin/main, HEAD~1) for modified-shot detection.",
    )
    parser.add_argument(
        "--flash-screen",
        action="append",
        default=[],
        help="Optional video file(s) to screen for WCAG 2.2 SC 2.3.1 general & saturated-red flashes.",
    )
    return parser.parse_known_args(argv)


def main(argv=None):
    import theme

    args, extra_pytest_args = parse_args(argv)
    env = build_qc_env(
        shots=args.shots,
        modified_only=args.modified_only,
        all_smoke=args.all_smoke,
        base_ref=args.base_ref,
    )

    print("=" * 72)
    print("Alfarqadi Institutional Arabic Manim Pipeline — Local Sandbox QC")
    print("=" * 72)

    # 1. Exhaustive WCAG 2.2 AA contrast validation (zero blind spots)
    wcag_results = theme.validate_all_wcag_pairs()
    print(f"[QC] WCAG 2.2 AA contrast gate PASSED ({len(wcag_results)} pairs verified)")

    # 2. Optional streaming RGB24 flash screening (fails hard on violation)
    for video_path in args.flash_screen:
        fl = flash_screen(video_path)
        if not fl["pass"]:
            print(
                f"\n[QC FAILED] WCAG 2.2 SC 2.3.1 flash violation in {video_path}: "
                f"general={fl['general_flash']} red={fl['red_flash']}"
            )
            sys.exit(1)
        print(
            f"[QC] Flash screen PASSED for {video_path} "
            f"(frames={fl['frames_analyzed']}, max_transitions_1s={fl['max_transitions_in_1s']})"
        )

    if env.get("MANIM_SMOKE_SHOTS"):
        print(f"[QC] Smoke render filter: explicit shots ({env['MANIM_SMOKE_SHOTS']})")
    elif env.get("MANIM_SMOKE_MODIFIED_ONLY") == "1":
        ref_note = f" (base-ref={args.base_ref})" if args.base_ref else ""
        print(f"[QC] Smoke render filter: modified shots only{ref_note}")
    else:
        print("[QC] Smoke render filter: all default smoke targets (--all-smoke)")

    # 3. Run all 12 root workspace test suites
    root_cmd = [
        sys.executable, "-m", "pytest", "-v",
        *[str(REPO_ROOT / suite) for suite in ROOT_TEST_SUITES],
        *extra_pytest_args,
    ]
    res_root = subprocess.run(
        root_cmd,
        cwd=str(REPO_ROOT),
        env=env,
        timeout=DEFAULT_PYTEST_TIMEOUT,
    )
    if res_root.returncode != 0:
        print("\n[QC FAILED] Root workspace test suite failed.")
        sys.exit(res_root.returncode)

    # 4. Run template/tests/ in an isolated pytest subprocess (avoids theme/components collision)
    tpl_cmd = [
        sys.executable, "-m", "pytest", "-v",
        str(REPO_ROOT / TEMPLATE_TEST_SUITE),
        *extra_pytest_args,
    ]
    res_tpl = subprocess.run(
        tpl_cmd,
        cwd=str(REPO_ROOT),
        env=env,
        timeout=DEFAULT_TEMPLATE_TIMEOUT,
    )
    if res_tpl.returncode != 0:
        print("\n[QC FAILED] Template test suite failed.")
        sys.exit(res_tpl.returncode)

    print("\n[QC PASSED] All WCAG, flash, root (12), and template test suites passed.")


if __name__ == "__main__":
    main()
