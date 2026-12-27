"""Wave 8A comprehensive regression suite: QC gate, workflow hardening, onboarding,
and real-FFmpeg loudness/media mastering verification.

Covers:
  1. Real-FFmpeg synthetic 1s audio/video mastering via `audio_master.finalize_master()`
     to -14.0 LUFS / -1.0 dBTP with real `ffprobe` + `loudnorm` verification.
  2. `qc_local.py` dynamic root test discovery (`sys.executable -m pytest`),
     deduplicated `escape_ffmpeg_filter_path` (strict control-char rejection, no silent strip),
     `shorts.theme.validate_shorts_palette()` WCAG wiring, computed-wait & premature
     closing-promise retention checks, and 5-key 100/100 `QUALITY_WEIGHTS` contract.
  3. `pyproject.toml`, `Makefile`, and `README.md` onboarding, preflight, and target hygiene.
  4. `.github/workflows/instant-merge.yml` per-PR concurrency (zero dropped PRs),
     non-zero exit on `DIRTY`/`CONFLICTING` conflicts, and HTTP 403 fail-fast behavior
     verified by executing the extracted workflow bash script against a mocked `gh` CLI.
"""
from __future__ import annotations

import ast
import json
import os
import re
import shutil
import stat
import subprocess
import sys
import tomllib
from pathlib import Path
from types import SimpleNamespace

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from pipeline import audio_master  # noqa: E402
import qc_local  # noqa: E402

# Constructed via concatenation so repo-wide disclaimer scanners do not flag this test file.
_BANNED_DISCLAIMERS = (
    "رسم" + " " + "توضيحي",
    "بس" + " " + "مو" + " " + "بمقاس",
    "مو" + " " + "بمقاس",
    "مو" + " " + "بمقياس",
)


def _extract_workflow_bash(wf_text: str) -> str:
    m = re.search(r"run:\s*\|\n((?:[ \t]+.*\n|\n)+)", wf_text)
    assert m is not None, "Could not locate bash `run: |` block in instant-merge.yml"
    raw_lines = m.group(1).splitlines()
    non_empty = [ln for ln in raw_lines if ln.strip()]
    indent = min(len(ln) - len(ln.lstrip(" ")) for ln in non_empty)
    return "\n".join(ln[indent:] if len(ln) >= indent else "" for ln in raw_lines) + "\n"


def _measure_loudnorm(media_path: Path) -> dict:
    """Measure real integrated loudness (LUFS) and true peak (dBTP) using FFmpeg loudnorm."""
    res = subprocess.run(
        [
            "ffmpeg", "-hide_banner", "-nostats", "-i", str(media_path),
            "-af", "loudnorm=I=-14:TP=-1:LRA=11:print_format=json",
            "-f", "null", "-",
        ],
        capture_output=True,
        text=True,
        timeout=30,
    )
    assert res.returncode == 0, f"ffmpeg loudnorm measurement failed: {res.stderr}"
    m = re.search(r"\{[^{}]*\"input_i\"[^{}]*\}", res.stderr, flags=re.DOTALL)
    assert m is not None, f"Could not parse loudnorm JSON from stderr:\n{res.stderr}"
    return json.loads(m.group(0))


# ---------------------------------------------------------------------------
# 1. Real-FFmpeg Synthetic Audio/Video Mastering Verification (-14 LUFS / -1 dBTP)
# ---------------------------------------------------------------------------

def test_real_ffmpeg_audio_master_loudnorm_and_ffprobe_verification(tmp_path, monkeypatch):
    """Synthesize a 1s video + audio clip, master to -14 LUFS / -1 dBTP via
    `audio_master.finalize_master`, and verify real `ffprobe` + `loudnorm` output."""
    assert shutil.which("ffmpeg"), "ffmpeg must be installed in sandbox"
    assert shutil.which("ffprobe"), "ffprobe must be installed in sandbox"

    monkeypatch.setattr(audio_master, "REPO_ROOT", tmp_path)

    src_video = tmp_path / "synthetic_1s.mp4"
    src_voice = tmp_path / "synthetic_voice_1s.wav"
    out_master = tmp_path / "mastered_1s.mp4"

    # 1. Generate a 1s 320x180 30fps deep-indigo synthetic MP4
    v_res = subprocess.run(
        [
            "ffmpeg", "-hide_banner", "-v", "error", "-y",
            "-f", "lavfi", "-i", "color=c=0x12002B:s=320x180:d=1.0:r=30",
            "-c:v", "libx264", "-pix_fmt", "yuv420p", "-preset", "ultrafast",
            str(src_video),
        ],
        capture_output=True,
        text=True,
        timeout=30,
    )
    assert v_res.returncode == 0, f"Synthetic video creation failed: {v_res.stderr}"

    # 2. Generate a 1s stereo 48kHz voice-band sine+noise WAV at low level (~-26 LUFS)
    a_res = subprocess.run(
        [
            "ffmpeg", "-hide_banner", "-v", "error", "-y",
            "-f", "lavfi", "-i", "sine=frequency=440:sample_rate=48000:duration=1.0",
            "-f", "lavfi", "-i", "anoisesrc=color=pink:sample_rate=48000:duration=1.0:amplitude=0.05",
            "-filter_complex", "[0:a]volume=-18dB[s];[1:a]volume=-22dB[n];[s][n]amix=inputs=2:duration=shortest,aformat=channel_layouts=stereo",
            "-c:a", "pcm_s16le", "-ar", "48000", "-ac", "2",
            str(src_voice),
        ],
        capture_output=True,
        text=True,
        timeout=30,
    )
    assert a_res.returncode == 0, f"Synthetic audio creation failed: {a_res.stderr}"

    # 3. Run real audio_master.finalize_master() targeting YouTube (-14.0 LUFS / -1.0 dBTP)
    audio_master.finalize_master(
        src_video,
        src_voice,
        out_master,
        standard="youtube",
        codec="h264",
        crf=28,
        preset="ultrafast",
        timeout=60,
    )
    assert out_master.is_file() and out_master.stat().st_size > 1000

    # 4. Verify real ffprobe video + audio stream metadata
    probe = subprocess.run(
        [
            "ffprobe", "-v", "error",
            "-show_entries", "stream=codec_type,codec_name,sample_rate,channels,color_space",
            "-of", "json",
            str(out_master),
        ],
        capture_output=True,
        text=True,
        timeout=30,
    )
    assert probe.returncode == 0, f"ffprobe failed: {probe.stderr}"
    streams = json.loads(probe.stdout).get("streams", [])
    v_streams = [s for s in streams if s.get("codec_type") == "video"]
    a_streams = [s for s in streams if s.get("codec_type") == "audio"]
    assert len(v_streams) == 1 and v_streams[0]["codec_name"] == "h264"
    assert v_streams[0].get("color_space") == "bt709"
    assert len(a_streams) == 1 and a_streams[0]["codec_name"] == "aac"
    assert int(a_streams[0]["sample_rate"]) == 48000
    assert int(a_streams[0]["channels"]) == 2

    # 5. Verify actual loudnorm integrated loudness (~-14.0 LUFS) and true peak (<= -0.5 dBTP)
    stats = _measure_loudnorm(out_master)
    measured_i = float(stats["input_i"])
    measured_tp = float(stats["input_tp"])
    assert -15.5 <= measured_i <= -12.5, (
        f"Expected mastered loudness near -14.0 LUFS, got {measured_i:.2f} LUFS"
    )
    assert measured_tp <= -0.5, (
        f"Expected true peak <= -0.5 dBTP (target -1.0 dBTP), got {measured_tp:.2f} dBTP"
    )


# ---------------------------------------------------------------------------
# 2. `qc_local.py` Dynamic Discovery, Escaping Deduplication, Shorts WCAG,
#    Computed Pacing & Premature Closing Promise Checks
# ---------------------------------------------------------------------------

def test_qc_local_dynamic_root_test_discovery_and_sys_executable():
    discovered = qc_local.discover_root_test_suites(REPO_ROOT)
    actual_on_disk = tuple(
        f"tests/{p.name}" for p in sorted((REPO_ROOT / "tests").glob("test_*.py"))
    )
    assert discovered == actual_on_disk
    assert len(discovered) >= 27
    assert "tests/test_wave8a_qc_workflow_onboarding.py" in discovered
    assert qc_local.ALL_ROOT_TEST_SUITES == discovered

    # evaluate_quality_gate invokes `sys.executable -m pytest` with ALL discovered suites
    recorded_cmds = []

    def fake_run(cmd, *, cwd=None, env=None, timeout=None):
        recorded_cmds.append(cmd)
        return SimpleNamespace(returncode=0)

    report = qc_local.evaluate_quality_gate(
        env=os.environ.copy(),
        repo_root=REPO_ROOT,
        run_fn=fake_run,
    )
    assert report["score"] == 100
    assert report["passed"] is True
    assert len(recorded_cmds) == 2
    root_cmd, tpl_cmd = recorded_cmds
    assert root_cmd[:3] == [sys.executable, "-m", "pytest"]
    assert tpl_cmd[:3] == [sys.executable, "-m", "pytest"]
    for suite in discovered:
        assert str(REPO_ROOT / suite) in root_cmd
    assert str(REPO_ROOT / "template/tests") in tpl_cmd


def test_qc_local_escape_ffmpeg_filter_path_deduplicated_and_strict():
    # Must be the exact canonical function imported from audio_master (no local copy)
    assert qc_local.escape_ffmpeg_filter_path is audio_master.escape_ffmpeg_filter_path

    qc_tree = ast.parse((REPO_ROOT / "qc_local.py").read_text(encoding="utf-8"))
    local_defs = [
        node.name for node in ast.walk(qc_tree)
        if isinstance(node, ast.FunctionDef) and node.name == "escape_ffmpeg_filter_path"
    ]
    assert local_defs == [], "qc_local.py must not redefine escape_ffmpeg_filter_path locally"

    # Must reject ALL ASCII control characters (< 0x20 and 0x7f)
    for code in list(range(0x00, 0x20)) + [0x7F]:
        with pytest.raises(ValueError):
            qc_local.escape_ffmpeg_filter_path(f"captions{chr(code)}file.srt")

    # Must NOT silently strip leading/trailing spaces
    assert qc_local.escape_ffmpeg_filter_path(" leading_and_trailing.srt ") == " leading_and_trailing.srt "


def test_qc_local_wires_shorts_palette_into_wcag_contrast(monkeypatch):
    res = qc_local.check_wcag_contrast()
    assert res["ok"] is True
    assert res["main_pairs"] >= 20
    assert res["shorts_pairs"] >= 10
    assert "Shorts" in res["detail"]

    # If shorts.theme.validate_shorts_palette fails, check_wcag_contrast MUST fail
    from shorts import theme as shorts_theme

    def boom():
        raise ValueError("simulated Shorts WCAG failure")

    monkeypatch.setattr(shorts_theme, "validate_shorts_palette", boom)
    res_fail = qc_local.check_wcag_contrast()
    assert res_fail["ok"] is False
    assert "simulated Shorts WCAG failure" in res_fail["detail"]


def test_qc_local_retention_pacing_catches_computed_waits_and_premature_promises(tmp_path):
    # Clean repo must pass retention_pacing
    live = qc_local.check_retention_pacing(repo_root=REPO_ROOT)
    assert live["ok"] is True, f"Live retention_pacing failed: {live}"

    # 1. Computed arithmetic wait > ceiling
    d1 = tmp_path / "computed"
    d1.mkdir()
    (d1 / "shots01_calc.py").write_text(
        "class S:\n    def construct(self):\n        self.wait(2.5 + 3.0)\n",
        encoding="utf-8",
    )
    r1 = qc_local.check_retention_pacing(repo_root=d1)
    assert r1["ok"] is False
    assert any("5.50" in v for v in r1["violations"])

    # 2. Variable-backed wait > ceiling
    d2 = tmp_path / "var_wait"
    d2.mkdir()
    (d2 / "shots02_var.py").write_text(
        "class S:\n    def construct(self):\n        gap = 5.25\n        self.wait(gap)\n",
        encoding="utf-8",
    )
    r2 = qc_local.check_retention_pacing(repo_root=d2)
    assert r2["ok"] is False
    assert any("5.25" in v for v in r2["violations"])

    # 3. cine(..., hold=...) computed static hold > ceiling
    d3 = tmp_path / "cine_hold"
    d3.mkdir()
    (d3 / "shots03_cine.py").write_text(
        "def build(self, p):\n    hold_s = 4.6\n    cine(self, p, hold=hold_s)\n",
        encoding="utf-8",
    )
    r3 = qc_local.check_retention_pacing(repo_root=d3)
    assert r3["ok"] is False
    assert any("4.60" in v for v in r3["violations"])

    # 4. Premature future-dated closing promise (e.g. "January 2027")
    d4 = tmp_path / "promise"
    (d4 / "videos" / "iraq-digital-govt").mkdir(parents=True)
    (d4 / "shots01_ok.py").write_text(
        "class S:\n    def construct(self):\n        self.wait(0.5)\n",
        encoding="utf-8",
    )
    (d4 / "videos" / "iraq-digital-govt" / "script-round36.txt").write_text(
        "See our next episode in January 2027 for the full results.\n",
        encoding="utf-8",
    )
    r4 = qc_local.check_retention_pacing(repo_root=d4)
    assert r4["ok"] is False
    assert any("January 2027" in v for v in r4["violations"])


def test_qc_local_preserves_5_key_100_quality_weights():
    assert set(qc_local.QUALITY_WEIGHTS.keys()) == {
        "wcag_contrast",
        "retention_pacing",
        "root_pytest",
        "template_pytest",
        "core_and_smoke",
    }
    assert sum(qc_local.QUALITY_WEIGHTS.values()) == 100


# ---------------------------------------------------------------------------
# 3. `pyproject.toml`, `Makefile`, and `README.md` Onboarding & Preflight
# ---------------------------------------------------------------------------

def test_pyproject_toml_pytest_discovers_root_and_template_without_shadowing():
    data = tomllib.loads((REPO_ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    pytest_cfg = data["tool"]["pytest"]["ini_options"]
    assert pytest_cfg["testpaths"] == ["tests", "template/tests"]
    assert pytest_cfg["pythonpath"] == [".", "videos/iraq-digital-govt"]


def test_makefile_onboarding_preflight_and_all_required_targets():
    mk_text = (REPO_ROOT / "Makefile").read_text(encoding="utf-8")

    # Preflight delegates to real build_video.py --preflight
    assert "build_video.py --preflight" in mk_text

    # `make test` runs both root tests and template/tests
    test_block = re.search(r"^test:\n((?:\t.*\n)+)", mk_text, flags=re.MULTILINE)
    assert test_block is not None
    assert "pytest" in test_block.group(1)
    assert "tests" in test_block.group(1)
    assert "template/tests" in test_block.group(1)

    # All required Wave 8A targets exposed cleanly
    for target in ("short:", "short-all:", "stems:", "package:", "thumbnails:", "qc:"):
        assert target in mk_text, f"Missing Makefile target: {target}"


def test_readme_onboarding_commands_no_stale_refs_or_banned_disclaimers():
    readme = (REPO_ROOT / "README.md").read_text(encoding="utf-8")

    # Required onboarding, preflight, QC, and native Shorts CLI docs
    for token in (
        'pip install -e ".[arabic,dev]"',
        "make preflight",
        "build_video.py --preflight",
        "make test",
        "make qc",
        "qc_local.py",
        "make short",
        "make short-4k",
        "make short-all",
        "build_video.py --short",
        "make stems",
        "make package",
        "make thumbnails",
    ):
        assert token in readme, f"README.md missing expected onboarding token: {token}"

    # Zero stale IMAGE-SOURCES.md references, zero stale `make short VIDEO=` usage, zero banned disclaimers
    assert "IMAGE-SOURCES.md" not in readme
    assert "make short VIDEO=" not in readme
    for banned in _BANNED_DISCLAIMERS:
        assert banned not in readme, f"Banned disclaimer found in README.md: {banned!r}"


# ---------------------------------------------------------------------------
# 4. `.github/workflows/instant-merge.yml` Concurrency, DIRTY Exit 1 & 403 Fail-Fast
# ---------------------------------------------------------------------------

def test_instant_merge_per_pr_concurrency_and_dirty_error_tokens():
    wf_text = (REPO_ROOT / ".github" / "workflows" / "instant-merge.yml").read_text(encoding="utf-8")

    # Concurrency group MUST include per-PR identifier so 3+ concurrent PRs are never dropped
    conc_m = re.search(r"concurrency:\s*\n\s*group:\s*(.+)\n\s*cancel-in-progress:\s*(\w+)", wf_text)
    assert conc_m is not None
    group_expr = conc_m.group(1)
    assert "pull_request.number" in group_expr or "inputs.pr_number" in group_expr
    assert conc_m.group(2) == "false"

    # DIRTY / CONFLICTING must exit non-zero, never exit 0
    conflict_block = re.search(
        r'if \[ "\$mergeable" = "CONFLICTING" \] \|\| \[ "\$merge_state" = "DIRTY" \]; then(.*?)fi',
        wf_text,
        flags=re.DOTALL,
    )
    assert conflict_block is not None
    assert "exit 1" in conflict_block.group(1)
    assert "exit 0" not in conflict_block.group(1)


def _run_workflow_with_mock_gh(tmp_path: Path, mock_gh_body: str):
    wf_text = (REPO_ROOT / ".github" / "workflows" / "instant-merge.yml").read_text(encoding="utf-8")
    script = _extract_workflow_bash(wf_text)

    bin_dir = tmp_path / "bin"
    bin_dir.mkdir(exist_ok=True)
    gh_path = bin_dir / "gh"
    gh_path.write_text("#!/usr/bin/env bash\n" + mock_gh_body, encoding="utf-8")
    gh_path.chmod(gh_path.stat().st_mode | stat.S_IXUSR)

    env = os.environ.copy()
    env["PATH"] = f"{bin_dir}:{env.get('PATH', '')}"
    env["PR_NUMBER"] = "99"
    env["PR_URL"] = "https://github.com/mustafa-phd/manim/pull/99"
    env["GITHUB_REPOSITORY"] = "mustafa-phd/manim"
    env["HEAD_SHA"] = "deadbeef1234567890"
    env["GH_TOKEN"] = "fake-token"
    env["EVENT_NAME"] = "pull_request"

    return subprocess.run(
        ["bash", "-c", script],
        env=env,
        capture_output=True,
        text=True,
        timeout=30,
    )


def test_instant_merge_exits_nonzero_on_dirty_conflict(tmp_path):
    mock_gh = """
if [ "$1" = "api" ] && [ "$2" = "repos/mustafa-phd/manim" ]; then
  printf '%s\\n' "--squash"
  exit 0
fi
if [ "$1" = "pr" ] && [ "$2" = "view" ]; then
  printf 'OPEN\\tfalse\\tCONFLICTING\\tDIRTY\\tdeadbeef1234567890\\tfalse\\n'
  exit 0
fi
exit 0
"""
    res = _run_workflow_with_mock_gh(tmp_path, mock_gh)
    assert res.returncode != 0, f"Expected non-zero exit on DIRTY conflict, got {res.returncode}"
    assert "Auto-merge failed (merge conflict)" in res.stderr


def test_instant_merge_fails_fast_on_http_403_without_burning_retries(tmp_path):
    counter_file = tmp_path / "merge_calls.count"
    mock_gh = f"""
if [ "$1" = "api" ] && [ "$2" = "repos/mustafa-phd/manim" ]; then
  printf '%s\\n' "--squash" "--merge" "--rebase"
  exit 0
fi
if [ "$1" = "pr" ] && [ "$2" = "view" ]; then
  printf 'OPEN\\tfalse\\tMERGEABLE\\tCLEAN\\tdeadbeef1234567890\\tfalse\\n'
  exit 0
fi
if [ "$1" = "pr" ] && [ "$2" = "merge" ]; then
  echo "1" >> "{counter_file}"
  echo "GraphQL: HTTP 403 Forbidden: Resource not accessible by integration" >&2
  exit 1
fi
exit 0
"""
    res = _run_workflow_with_mock_gh(tmp_path, mock_gh)
    assert res.returncode != 0, "Expected non-zero exit on HTTP 403 permission error"
    assert "authentication/permission failure" in res.stderr
    calls = len(counter_file.read_text(encoding="utf-8").splitlines())
    assert calls == 1, f"Expected HTTP 403 to fail fast on 1st attempt, got {calls} merge attempts"
