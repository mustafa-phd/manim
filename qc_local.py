#!/usr/bin/env python3
"""Standalone local sandbox QC gate for the institutional Arabic Manim pipeline.

Runs all quality checks (WCAG 2.2 AA, Arabic RTL/BiDi, logo, 28-module imports,
media allowlist & integrity, Netflix Arabic captions, and Manim smoke renders)
and prints a concise pass/fail institutional report.
"""
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent


def main():
    print("=" * 72)
    print("Alfarqadi Institutional Arabic Manim Pipeline — Local Sandbox QC")
    print("=" * 72)
    cmd = [sys.executable, "-m", "pytest", "-v", str(REPO_ROOT / "tests" / "test_video_pipeline.py")]
    res = subprocess.run(cmd, cwd=str(REPO_ROOT))
    if res.returncode != 0:
        print("\n[QC FAILED] Fix all failing checks before delivery.")
        sys.exit(res.returncode)
    print("\n[QC PASSED] All institutional pipeline checks and smoke renders passed.")


if __name__ == "__main__":
    main()
