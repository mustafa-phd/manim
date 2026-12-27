#!/usr/bin/env python3
"""Standalone local sandbox QC gate for the institutional Arabic Manim pipeline.

Runs all quality checks (WCAG 2.2 AA, Arabic RTL/BiDi, logo, 28-module imports,
media allowlist & integrity, Netflix Arabic captions, and modified-shot-only
Manim smoke renders) and prints a concise pass/fail institutional report.
"""
import argparse
import os
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent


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
    return parser.parse_known_args(argv)


def main(argv=None):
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
    if env.get("MANIM_SMOKE_SHOTS"):
        print(f"[QC] Smoke render filter: explicit shots ({env['MANIM_SMOKE_SHOTS']})")
    elif env.get("MANIM_SMOKE_MODIFIED_ONLY") == "1":
        ref_note = f" (base-ref={args.base_ref})" if args.base_ref else ""
        print(f"[QC] Smoke render filter: modified shots only{ref_note}")
    else:
        print("[QC] Smoke render filter: all default smoke targets (--all-smoke)")

    cmd = [
        sys.executable, "-m", "pytest", "-v",
        str(REPO_ROOT / "tests" / "test_video_pipeline.py"),
        str(REPO_ROOT / "tests" / "test_font_and_disclaimer_enforcement.py"),
        str(REPO_ROOT / "tests" / "test_all_shots_4k_backgrounds.py"),
        *extra_pytest_args,
    ]
    res = subprocess.run(cmd, cwd=str(REPO_ROOT), env=env)
    if res.returncode != 0:
        print("\n[QC FAILED] Fix all failing checks before delivery.")
        sys.exit(res.returncode)
    print("\n[QC PASSED] All institutional pipeline checks and smoke renders passed.")


if __name__ == "__main__":
    main()
