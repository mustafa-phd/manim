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
import ast
import importlib
import json
import os
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

# Core 12 workspace test suites (kept exact for backwards-compatible test_media_and_plates.py contract)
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

# Extended Wave 3 / Wave 4B root test suites executed alongside ROOT_TEST_SUITES
EXTENDED_ROOT_TEST_SUITES = (
    "tests/test_growth_and_localization.py",
    "tests/test_retention_hook_endscreen.py",
    "tests/test_cli_security_qc_gate.py",
)

ALL_ROOT_TEST_SUITES = ROOT_TEST_SUITES + EXTENDED_ROOT_TEST_SUITES

TEMPLATE_TEST_SUITE = "template/tests"

DEFAULT_PYTEST_TIMEOUT = 600
DEFAULT_TEMPLATE_TIMEOUT = 300
DEFAULT_FFMPEG_TIMEOUT = 120

# Deterministic 100/100 Quality Gate weights (sum == 100)
QUALITY_WEIGHTS = {
    "wcag_contrast": 25,
    "retention_pacing": 20,
    "root_pytest": 25,
    "template_pytest": 15,
    "core_and_smoke": 15,
}
MAX_STATIC_HOLD_SECONDS = 4.0
STRICT_HOLD_SHOT_FILES = ("shots11_data.py", "shots14_tests.py")
STRICT_STATIC_HOLD_SECONDS = 1.0
CORE_MODULES = ("theme", "arabic_text", "audio_master", "build_video", "components", "realmedia")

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
    parser.add_argument(
        "--score-json",
        help="Optional path to write structured 0-100 quality gate breakdown JSON.",
    )
    return parser.parse_known_args(argv)


# ---------------------------------------------------------------------------
# Deterministic 100/100 Architectural & Quality Score Gate
# ---------------------------------------------------------------------------

def check_wcag_contrast():
    """Verify exhaustive WCAG 2.2 AA contrast across all theme token pairs."""
    import theme

    try:
        pairs = theme.validate_all_wcag_pairs()
        return {
            "name": "wcag_contrast",
            "ok": True,
            "detail": f"WCAG 2.2 AA gate passed ({len(pairs)} pairs verified)",
        }
    except Exception as exc:
        return {
            "name": "wcag_contrast",
            "ok": False,
            "detail": f"WCAG 2.2 AA gate failed: {exc}",
        }


def check_retention_pacing(
    repo_root=REPO_ROOT,
    max_static_hold=MAX_STATIC_HOLD_SECONDS,
    strict_files=STRICT_HOLD_SHOT_FILES,
    strict_limit=STRICT_STATIC_HOLD_SECONDS,
):
    """AST audit of static `self.wait(duration)` holds across all `shots*.py` modules."""
    root = Path(repo_root)
    shot_files = sorted(root.glob("shots*.py"))
    violations = []
    waits_checked = 0

    for sf in shot_files:
        tree = ast.parse(sf.read_text(encoding="utf-8"), filename=str(sf))
        limit = strict_limit if sf.name in strict_files else max_static_hold
        for node in ast.walk(tree):
            if (
                isinstance(node, ast.Call)
                and isinstance(node.func, ast.Attribute)
                and node.func.attr == "wait"
                and node.args
                and isinstance(node.args[0], ast.Constant)
                and isinstance(node.args[0].value, (int, float))
                and not isinstance(node.args[0].value, bool)
            ):
                waits_checked += 1
                val = float(node.args[0].value)
                if val > limit:
                    violations.append(f"{sf.name}:{node.lineno} wait({val}s) > {limit}s")

    ok = len(shot_files) > 0 and not violations
    detail = (
        f"{len(shot_files)} shot modules audited ({waits_checked} static waits, 0 > ceiling)"
        if ok
        else (
            "No shots*.py files found"
            if not shot_files
            else f"{len(violations)} static-hold violation(s): {', '.join(violations[:5])}"
        )
    )
    return {
        "name": "retention_pacing",
        "ok": ok,
        "detail": detail,
        "violations": violations,
    }


def check_core_and_smoke(
    *,
    shots=None,
    modified_only=True,
    all_smoke=False,
    base_ref=None,
    flash_videos=(),
    repo_root=REPO_ROOT,
):
    """Verify core pipeline modules import cleanly, modified-shot smoke policy resolves
    without re-rendering unmodified shots, and any requested flash screens pass."""
    import build_video

    errors = []
    for mod_name in CORE_MODULES:
        try:
            importlib.import_module(mod_name)
        except Exception as exc:
            errors.append(f"import {mod_name}: {exc}")

    smoke_targets = []
    try:
        smoke_targets = build_video.resolve_smoke_targets(
            shots=shots,
            modified_only=modified_only and not all_smoke and not shots,
            base_ref=base_ref,
            repo_root=repo_root,
        )
    except Exception as exc:
        errors.append(f"smoke target resolution: {exc}")

    for video_path in flash_videos or ():
        try:
            fl = flash_screen(video_path)
            if not fl["pass"]:
                errors.append(
                    f"flash violation in {video_path} "
                    f"(general={fl['general_flash']['max_transitions_in_1s']}, "
                    f"red={fl['red_flash']['max_transitions_in_1s']})"
                )
        except Exception as exc:
            errors.append(f"flash screen {video_path}: {exc}")

    ok = not errors
    if ok:
        smoke_note = (
            f"{len(smoke_targets)} target(s) resolved"
            if smoke_targets
            else "0 modified shots (unmodified shots skipped)"
        )
        detail = f"{len(CORE_MODULES)} core modules ready; smoke policy ok ({smoke_note})"
    else:
        detail = "; ".join(errors)
    return {
        "name": "core_and_smoke",
        "ok": ok,
        "detail": detail,
        "smoke_targets": [t[1] for t in smoke_targets],
    }


def compute_quality_score(check_results, weights=QUALITY_WEIGHTS):
    """Compute deterministic 0..100 quality score and structured breakdown from check results."""
    by_name = {c["name"]: c for c in check_results}
    breakdown = []
    total_score = 0
    max_score = sum(weights.values())

    for name, max_pts in weights.items():
        rec = by_name.get(name, {"ok": False, "detail": "check did not run"})
        ok = bool(rec.get("ok"))
        pts = max_pts if ok else 0
        total_score += pts
        breakdown.append({
            "name": name,
            "points": pts,
            "max_points": max_pts,
            "ok": ok,
            "detail": rec.get("detail", ""),
        })

    return {
        "score": total_score,
        "max_score": max_score,
        "passed": total_score == max_score,
        "breakdown": breakdown,
    }


def format_quality_score_report(report):
    """Format the structured 0-100 quality gate breakdown for console output."""
    lines = [
        "-" * 72,
        f"QUALITY GATE SCORE: {report['score']}/{report['max_score']} "
        f"({'PASS' if report['passed'] else 'FAIL'})",
        "-" * 72,
    ]
    for item in report["breakdown"]:
        tag = "PASS" if item["ok"] else "FAIL"
        lines.append(
            f"  [{tag}] {item['name']:18s} {item['points']:2d}/{item['max_points']:2d}  {item['detail']}"
        )
    lines.append("-" * 72)
    return "\n".join(lines)


def _run_subprocess(cmd, *, cwd=None, env=None, timeout=DEFAULT_PYTEST_TIMEOUT):
    return subprocess.run(cmd, cwd=cwd, env=env, timeout=timeout)


def evaluate_quality_gate(
    *,
    env,
    extra_pytest_args=(),
    shots=None,
    modified_only=True,
    all_smoke=False,
    base_ref=None,
    flash_videos=(),
    repo_root=REPO_ROOT,
    run_fn=_run_subprocess,
):
    """Run all quality gate dimensions and return the deterministic 0-100 score report."""
    root = Path(repo_root)
    checks = [
        check_wcag_contrast(),
        check_retention_pacing(repo_root=root),
        check_core_and_smoke(
            shots=shots,
            modified_only=modified_only,
            all_smoke=all_smoke,
            base_ref=base_ref,
            flash_videos=flash_videos,
            repo_root=root,
        ),
    ]

    # Root pytest suites (core 12 + extended Wave 3 / Wave 4B suites)
    root_cmd = [
        sys.executable, "-m", "pytest", "-v",
        *[str(root / suite) for suite in ALL_ROOT_TEST_SUITES],
        *extra_pytest_args,
    ]
    res_root = run_fn(
        root_cmd,
        cwd=str(root),
        env=env,
        timeout=DEFAULT_PYTEST_TIMEOUT,
    )
    checks.append({
        "name": "root_pytest",
        "ok": res_root.returncode == 0,
        "detail": (
            f"All {len(ALL_ROOT_TEST_SUITES)} root pytest suites passed"
            if res_root.returncode == 0
            else f"Root pytest exited with code {res_root.returncode}"
        ),
    })

    # Isolated template pytest suite (avoids template/brand/theme.py collision with root theme.py)
    tpl_cmd = [
        sys.executable, "-m", "pytest", "-v",
        str(root / TEMPLATE_TEST_SUITE),
        *extra_pytest_args,
    ]
    res_tpl = run_fn(
        tpl_cmd,
        cwd=str(root),
        env=env,
        timeout=DEFAULT_TEMPLATE_TIMEOUT,
    )
    checks.append({
        "name": "template_pytest",
        "ok": res_tpl.returncode == 0,
        "detail": (
            "Template pytest suite passed"
            if res_tpl.returncode == 0
            else f"Template pytest exited with code {res_tpl.returncode}"
        ),
    })

    return compute_quality_score(checks)


def main(argv=None):
    args, extra_pytest_args = parse_args(argv)
    env = build_qc_env(
        shots=args.shots,
        modified_only=args.modified_only,
        all_smoke=args.all_smoke,
        base_ref=args.base_ref,
    )

    print("=" * 72)
    print("Alfarqadi Institutional Arabic Manim Pipeline — Local Sandbox QC (100/100 Gate)")
    print("=" * 72)

    if env.get("MANIM_SMOKE_SHOTS"):
        print(f"[QC] Smoke render filter: explicit shots ({env['MANIM_SMOKE_SHOTS']})")
    elif env.get("MANIM_SMOKE_MODIFIED_ONLY") == "1":
        ref_note = f" (base-ref={args.base_ref})" if args.base_ref else ""
        print(f"[QC] Smoke render filter: modified shots only{ref_note}")
    else:
        print("[QC] Smoke render filter: all default smoke targets (--all-smoke)")

    report = evaluate_quality_gate(
        env=env,
        extra_pytest_args=extra_pytest_args,
        shots=args.shots,
        modified_only=args.modified_only,
        all_smoke=args.all_smoke,
        base_ref=args.base_ref,
        flash_videos=args.flash_screen,
        repo_root=REPO_ROOT,
    )

    print(format_quality_score_report(report))

    if args.score_json:
        out_p = Path(args.score_json)
        out_p.parent.mkdir(parents=True, exist_ok=True)
        out_p.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")

    if report["score"] < 100 or not report["passed"]:
        print(f"\n[QC FAILED] Quality gate score {report['score']}/100 < 100.")
        sys.exit(1)

    print(f"\n[QC PASSED] 100/100 Quality Gate verified ({len(ALL_ROOT_TEST_SUITES)} root + template suites).")


if __name__ == "__main__":
    main()
