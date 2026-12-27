"""Comprehensive verification suite for Wave 2 Task C:
  1. `.github/workflows/instant-merge.yml` hardening & race-condition elimination
  2. `audio_master.py` procedural SFX, chapter SFX timeline mapping, subprocess timeouts,
     FFmpeg subtitle path escaping, lossless mezzanine concat, and native 9:16 -14 LUFS Shorts
  3. Root `Makefile` reconciliation, CLI flags, help target, and native 9:16 Shorts wiring
  4. `deliver/captions*.{srt,vtt}` WebVTT `Language: ar`, RTL/BiDi compliance, and zero drift

Run via: pytest -v tests/test_audio_and_workflow.py
"""
from __future__ import annotations

import ast
import json
import re
import struct
import subprocess
import sys
import wave
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
TEMPLATE_SCRIPTS = REPO_ROOT / "template" / "scripts"

for p in (str(REPO_ROOT), str(TEMPLATE_SCRIPTS)):
    if p not in sys.path:
        sys.path.insert(0, p)

from pipeline import audio_master  # noqa: E402
import captions as cap_mod  # noqa: E402


# ---------------------------------------------------------------------------
# 1. `.github/workflows/instant-merge.yml` Hardening
# ---------------------------------------------------------------------------

def _extract_workflow_bash(wf_text: str) -> str:
    m = re.search(r"run:\s*\|\n((?:[ \t]+.*\n|\n)+)", wf_text)
    assert m is not None, "Could not locate bash `run: |` block in instant-merge.yml"
    raw_lines = m.group(1).splitlines()
    non_empty = [ln for ln in raw_lines if ln.strip()]
    indent = min(len(ln) - len(ln.lstrip(" ")) for ln in non_empty)
    return "\n".join(ln[indent:] if len(ln) >= indent else "" for ln in raw_lines) + "\n"


def test_instant_merge_workflow_lean_and_serialized():
    wf_path = REPO_ROOT / ".github" / "workflows" / "instant-merge.yml"
    assert wf_path.exists()
    wf_text = wf_path.read_text(encoding="utf-8")

    # Lean CI guarantees: ubuntu-latest, short timeout, no checkout, no Manim renders or video QC
    assert "runs-on: ubuntu-latest" in wf_text
    timeout_m = re.search(r"timeout-minutes:\s*(\d+)", wf_text)
    assert timeout_m is not None
    assert 1 <= int(timeout_m.group(1)) <= 10, f"Workflow timeout too long: {timeout_m.group(1)}m"
    assert "actions/checkout" not in wf_text
    assert "manim render" not in wf_text.lower()
    assert "qc_local.py" not in wf_text

    # Concurrency serializes per repository + base branch without cancelling in-flight merges
    assert "concurrency:" in wf_text
    assert "cancel-in-progress: false" in wf_text
    assert "base.ref" in wf_text or "github.repository" in wf_text


def test_instant_merge_workflow_behind_retry_and_no_silent_exit():
    wf_path = REPO_ROOT / ".github" / "workflows" / "instant-merge.yml"
    wf_text = wf_path.read_text(encoding="utf-8")

    for required in (
        "pull-requests: write",
        "contents: write",
        "set -euo pipefail",
        "--match-head-commit",
        "BEHIND",
        "update-branch",
        "CONFLICTING",
        "allow_squash_merge",
        "allow_merge_commit",
        "--auto",
        "MAX_MERGE_ROUNDS",
        "update_behind_branch_and_poll",
        "poll_mergeability",
        "::error title=Auto-merge failed::",
    ):
        assert required in wf_text, f"Missing workflow hardening token: {required}"

    # Must NEVER silently exit 0 assuming GITHUB_TOKEN push triggers synchronize
    assert "deferring to synchronize event" not in wf_text.lower()
    assert "deferring to newer run" not in wf_text.lower()

    # Validate bash syntax cleanly with `bash -n`
    script = _extract_workflow_bash(wf_text)
    res = subprocess.run(["bash", "-n"], input=script, text=True, capture_output=True, timeout=15)
    assert res.returncode == 0, f"Bash syntax error in instant-merge.yml: {res.stderr}"


# ---------------------------------------------------------------------------
# 2. `audio_master.py` — Procedural SFX, Chapter Mapping, Timeouts, Escaping,
#    Mezzanine Concat & Native 9:16 -14 LUFS Shorts
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("preset_name", sorted(audio_master.SFX_PRESETS.keys()))
def test_procedural_sfx_synthesis_generates_valid_playable_wav(tmp_path, preset_name):
    out_wav = tmp_path / "sfx" / audio_master.SFX_PRESETS[preset_name]["file"]
    result = audio_master.synthesize_sfx_wav(preset_name, out_wav)
    assert result == out_wav
    assert out_wav.is_file()
    assert out_wav.stat().st_size > 44

    # Verify standard RIFF/WAVE PCM header and non-silent audio frames
    raw_header = out_wav.read_bytes()[:12]
    assert raw_header[:4] == b"RIFF"
    assert raw_header[8:12] == b"WAVE"

    with wave.open(str(out_wav), "rb") as wf:
        assert wf.getnchannels() == 2
        assert wf.getsampwidth() == 2
        assert wf.getframerate() == 48000
        n_frames = wf.getnframes()
        assert n_frames > 1000
        raw_frames = wf.readframes(n_frames)

    samples = struct.unpack(f"<{len(raw_frames) // 2}h", raw_frames)
    peak = max(abs(s) for s in samples)
    assert 500 < peak <= 32767, f"Unexpected synthesized peak amplitude for {preset_name}: {peak}"


def test_build_sfx_timeline_synthesizes_missing_assets_on_demand(tmp_path):
    sfx_dir = tmp_path / "sfx"
    out_tl = tmp_path / "sfx.timeline.json"

    payload, path = audio_master.build_sfx_timeline(
        [
            {"t": 12.5, "preset": "hero_pop"},
            {"t": 0.5, "preset": "transition"},
            {"t": 5.0, "preset": "counter_tick"},
            {"t": 8.0, "preset": "alert"},
            {"t": 15.0, "preset": "stinger"},
        ],
        sfx_dir=sfx_dir,
        out_path=out_tl,
        ensure_assets=True,
    )
    assert path == out_tl and out_tl.is_file()
    assert [s["t"] for s in payload["sounds"]] == [0.5, 5.0, 8.0, 12.5, 15.0]
    for s in payload["sounds"]:
        wav_path = Path(s["file"])
        assert wav_path.is_file() and wav_path.stat().st_size > 44

    # When ensure_assets=False and require_files=True, missing files still raise FileNotFoundError
    with pytest.raises(FileNotFoundError):
        audio_master.build_sfx_timeline(
            [{"t": 1.0, "preset": "transition"}],
            sfx_dir=tmp_path / "empty_sfx",
            out_path=tmp_path / "fail.json",
            require_files=True,
            ensure_assets=False,
        )


def test_chapter_sfx_timeline_crossfade_offset_mapping(tmp_path):
    sfx_dir = tmp_path / "sfx"
    ch1_tl = tmp_path / "sfx-ch01.timeline.json"
    ch2_tl = tmp_path / "sfx-ch02.timeline.json"
    ch3_tl = tmp_path / "sfx-ch03.timeline.json"

    ch1_tl.write_text(json.dumps({
        "sounds": [
            {"t": 2.0, "file": "whoosh_soft.wav", "gain_db": -18.0, "preset": "transition"},
            {"t": 10.5, "file": "pop_subtle.wav", "gain_db": -16.0, "preset": "hero_pop"},
        ]
    }), encoding="utf-8")
    ch2_tl.write_text(json.dumps({
        "sounds": [
            {"t": 0.0, "file": "tick_clean.wav", "gain_db": -22.0, "preset": "counter_tick"},
            {"t": 5.25, "file": "chime_low.wav", "gain_db": -15.0, "preset": "alert"},
        ]
    }), encoding="utf-8")
    ch3_tl.write_text(json.dumps({
        "sounds": [
            {"t": 1.5, "file": "stinger_subtle.wav", "gain_db": -16.0, "preset": "stinger"},
        ]
    }), encoding="utf-8")

    # Durations: 53.0s, 92.0s, 40.0s with xfade=0.45s
    # Offsets: ch01=0.0, ch02=53.0-0.45=52.55, ch03=52.55+92.0-0.45=144.10
    # Total duration: 144.10 + 40.0 = 184.10s
    offsets, total_dur = audio_master.compute_chapter_offsets([53.0, 92.0, 40.0], xfade_dur=0.45)
    assert offsets == pytest.approx([0.0, 52.55, 144.10], abs=1e-6)
    assert total_dur == pytest.approx(184.10, abs=1e-6)

    merged, out_path = audio_master.merge_chapter_sfx_timelines(
        [
            {"chapter_id": "ch01", "duration": 53.0, "timeline_path": ch1_tl},
            {"chapter_id": "ch02", "duration": 92.0, "timeline_path": ch2_tl},
            {"chapter_id": "ch03", "duration": 40.0, "timeline_path": ch3_tl},
        ],
        xfade_dur=0.45,
        sfx_dir=sfx_dir,
        out_path=tmp_path / "master_sfx.timeline.json",
        add_chapter_transitions=True,
        ensure_assets=True,
    )
    assert out_path.is_file()
    assert merged["total_duration"] == pytest.approx(184.10, abs=1e-4)

    # Original 5 cues + 2 auto chapter boundary transitions = 7 cues, monotonically sorted
    times = [s["t"] for s in merged["sounds"]]
    assert times == sorted(times)
    assert len(times) == 7
    assert 2.0 in times
    assert 10.5 in times
    assert 52.55 in times
    assert 57.8 in times      # 52.55 + 5.25
    assert 144.1 in times     # boundary transition ch02->ch03
    assert 145.6 in times     # 144.10 + 1.50

    # Every referenced WAV asset was synthesized on demand
    for s in merged["sounds"]:
        assert Path(s["file"]).is_file()


def test_audio_master_all_subprocess_calls_have_explicit_timeout():
    """AST verification: 100% of subprocess.run / Popen / check_call / check_output calls
    in audio_master.py MUST pass an explicit `timeout=` keyword argument."""
    src_path = REPO_ROOT / "pipeline" / "audio_master.py"
    tree = ast.parse(src_path.read_text(encoding="utf-8"), filename=str(src_path))

    subprocess_calls = []
    missing_timeout = []
    watched = {"run", "Popen", "call", "check_call", "check_output"}

    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        func = node.func
        is_sub = (
            isinstance(func, ast.Attribute)
            and isinstance(func.value, ast.Name)
            and func.value.id == "subprocess"
            and func.attr in watched
        )
        if not is_sub:
            continue
        subprocess_calls.append(node.lineno)
        kw_names = {kw.arg for kw in node.keywords if kw.arg is not None}
        if "timeout" not in kw_names:
            missing_timeout.append((node.lineno, ast.unparse(node)))

    assert len(subprocess_calls) >= 4, "Expected >= 4 subprocess calls in audio_master.py"
    assert not missing_timeout, f"Subprocess calls missing explicit timeout=: {missing_timeout}"


def test_ffmpeg_subtitle_filter_path_escaping_and_control_char_rejection():
    special_path = r"C:\dir\sub:name'quote,comma;semi[0]end.srt"
    escaped = audio_master.escape_ffmpeg_filter_path(special_path)

    assert r"\\" in escaped
    assert r"\:" in escaped
    assert r"\'" in escaped
    assert r"\," in escaped
    assert r"\;" in escaped
    assert r"\[" in escaped
    assert r"\]" in escaped

    # Reject control characters / newlines / NUL bytes
    for bad in ("sub\n.srt", "sub\r.srt", "sub\t.srt", "sub\x00.srt", ""):
        with pytest.raises(ValueError):
            audio_master.escape_ffmpeg_filter_path(bad)

    # Subtitle filter enforces strict Noto Kufi Arabic + high-contrast WCAG AA box
    filt = audio_master.build_subtitle_filter(special_path)
    assert "FontName=Noto Kufi Arabic" in filt
    assert "BorderStyle=4" in filt
    assert "BackColour=&H332B0012" in filt
    assert "PrimaryColour=&H00FFF7E6" in filt
    assert "subtitles=filename=" in filt

    with pytest.raises(ValueError):
        audio_master.build_subtitle_filter("ok.srt", font_name="DejaVu Sans")


def test_concat_chapters_avoids_double_lossy_encoding():
    # Default mezzanine mode (ffv1) — zero lossy libx264 re-encoding
    cmd_ffv1 = audio_master.build_concat_chapters_cmd(
        ["ch01.mp4", "ch02.mp4"], "master_mezzanine.mkv",
        durations=[53.0, 92.0], xfade_dur=0.45, mezzanine_codec="ffv1",
    )
    joined_ffv1 = " ".join(cmd_ffv1)
    assert "-c:v ffv1" in joined_ffv1
    assert "libx264" not in joined_ffv1
    assert "-colorspace bt709" in joined_ffv1
    assert "-color_primaries bt709" in joined_ffv1
    assert "-color_trc bt709" in joined_ffv1
    assert "offset=52.550" in joined_ffv1

    # ProRes 422 HQ mezzanine mode
    cmd_prores = audio_master.build_concat_chapters_cmd(
        ["ch01.mp4", "ch02.mp4"], "master_mezzanine.mov",
        durations=[53.0, 92.0], mezzanine_codec="prores",
    )
    assert "-c:v prores_ks" in " ".join(cmd_prores)

    # Lossless H.264 (-crf 0) mezzanine mode
    cmd_h264_ll = audio_master.build_concat_chapters_cmd(
        ["ch01.mp4", "ch02.mp4"], "master_mezzanine.mp4",
        durations=[53.0, 92.0], mezzanine_codec="h264_lossless",
    )
    assert "-crf 0" in " ".join(cmd_h264_ll)

    # Single chapter mezzanine uses stream copy (zero re-encoding)
    cmd_single = audio_master.build_concat_chapters_cmd(["ch01.mp4"], "single.mp4")
    assert "-c copy" in " ".join(cmd_single)

    # Single-pass final delivery includes BT.709 tags and +faststart
    cmd_delivery = audio_master.build_concat_chapters_cmd(
        ["ch01.mp4", "ch02.mp4"], "final_delivery.mp4",
        durations=[53.0, 92.0], delivery=True,
    )
    joined_del = " ".join(cmd_delivery)
    assert "-colorspace bt709" in joined_del
    assert "-movflags +faststart" in joined_del


def test_native_9_16_shorts_and_minus_14_lufs_loudness():
    assert audio_master.LOUDNESS_TARGETS["short"] == {"lufs": -14.0, "tp": -1.0}
    assert audio_master.LOUDNESS_TARGETS["youtube"] == {"lufs": -14.0, "tp": -1.0}

    # 1080x1920 vertical Short
    cmd_1080 = audio_master.build_vertical_short_cmd(
        "native_short.mp4", "short_1080x1920.mp4",
        subtitles_srt="deliver/captions_short.ar.srt",
        width=1080, height=1920,
    )
    joined_1080 = " ".join(cmd_1080)
    assert "scale=1080:1920:force_original_aspect_ratio=increase" in joined_1080
    assert "crop=1080:1920" in joined_1080
    assert "pad=" not in joined_1080, "16:9 letterboxing via pad= must not be used on Shorts"
    assert "loudnorm=I=-14.0:TP=-1.0" in joined_1080
    assert "-colorspace bt709" in joined_1080
    assert "-color_primaries bt709" in joined_1080
    assert "-color_trc bt709" in joined_1080
    assert "-movflags +faststart" in joined_1080
    assert "FontName=Noto Kufi Arabic" in joined_1080
    assert "MarginV=260" in joined_1080

    # 4K 2160x3840 vertical Short
    cmd_4k = audio_master.build_vertical_short_cmd(
        "native_short_4k.mp4", "short_2160x3840.mp4",
        subtitles_srt="deliver/captions_short.ar.srt",
        width=2160, height=3840,
    )
    joined_4k = " ".join(cmd_4k)
    assert "scale=2160:3840" in joined_4k
    assert "crop=2160:3840" in joined_4k
    assert "pad=" not in joined_4k
    assert "loudnorm=I=-14.0:TP=-1.0" in joined_4k

    # Non-9:16 resolution rejected
    with pytest.raises(ValueError, match="9:16"):
        audio_master.build_vertical_short_cmd("in.mp4", "out.mp4", width=1920, height=1080)


# ---------------------------------------------------------------------------
# 3. Root `Makefile` Reconciliation
# ---------------------------------------------------------------------------

def test_root_makefile_reconciliation_and_targets():
    mk_path = REPO_ROOT / "Makefile"
    assert mk_path.exists()
    mk_text = mk_path.read_text(encoding="utf-8")

    # No internal jargon
    for forbidden in ("7th Loop", "round36", "helium"):
        assert forbidden.lower() not in mk_text.lower(), f"Internal jargon {forbidden!r} found in Makefile"

    # Required targets exist
    for target in (
        "help:", "preflight:", "assets:", "captions:", "short-captions:",
        "validate-captions:", "sfx:", "align:", "thumbnails:", "smoke:",
        "preview:", "master:", "finalize:", "short:", "short-4k:",
        "test:", "test-audio:", "qc:", "clean:",
    ):
        assert target in mk_text, f"Missing Makefile target: {target}"

    # Preview & master must NOT force unnecessary `assets captions` rebuilds
    assert not re.search(r"^preview:\s*.*(assets|captions)", mk_text, re.MULTILINE)
    assert not re.search(r"^master:\s*.*(assets|captions)", mk_text, re.MULTILINE)

    # Native 9:16 Shorts wiring
    assert "SHORT_SCENE ?= IraqTrillionShortScene" in mk_text
    assert "videos/iraq-digital-govt/shorts/scene.py $(SHORT_SCENE)" in mk_text or "videos/iraq-digital-govt/shorts/scene.py IraqTrillionShortScene" in mk_text
    assert "1080,1920" in mk_text
    assert "2160,3840" in mk_text

    # Finalize wires TIMELINE and MUSIC flags
    assert "--timeline" in mk_text and "TIMELINE" in mk_text
    assert "--music" in mk_text and "MUSIC" in mk_text

    # Every referenced repo Python script exists on disk
    for script_rel in re.findall(r"([A-Za-z0-9_./-]+\.py)", mk_text):
        assert (REPO_ROOT / script_rel).is_file(), f"Makefile references missing script: {script_rel}"

    # `make help` executes cleanly
    res = subprocess.run(["make", "help"], cwd=str(REPO_ROOT), capture_output=True, text=True, timeout=15)
    assert res.returncode == 0, f"`make help` failed: {res.stderr}"
    assert "preflight" in res.stdout and "thumbnails" in res.stdout and "short-4k" in res.stdout


# ---------------------------------------------------------------------------
# 4. Delivered Captions (`deliver/captions*.{srt,vtt}`)
# ---------------------------------------------------------------------------

def test_delivered_captions_vtt_headers_rtl_marks_and_zero_drift():
    deliver = REPO_ROOT / "deliver"
    srt_files = sorted(deliver.glob("captions*.srt"))
    vtt_files = sorted(deliver.glob("captions*.vtt"))

    assert len(srt_files) >= 2, "Expected long-form and short-form SRT files in deliver/"
    assert len(vtt_files) >= 2, "Expected long-form and short-form VTT files in deliver/"

    # Language-aware VTT header validation (.ar.vtt / default Arabic vs .en.vtt)
    for vtt in vtt_files:
        head_lines = [ln.strip() for ln in vtt.read_text(encoding="utf-8").splitlines()[:5]]
        assert head_lines[0] == "WEBVTT", f"{vtt.name} missing WEBVTT header"
        if vtt.name.endswith(".en.vtt"):
            assert "Kind: captions" in head_lines[:3], f"{vtt.name} missing `Kind: captions` header"
            assert "Language: en" in head_lines[:3], f"{vtt.name} missing `Language: en` header"
        else:
            assert "Language: ar" in head_lines[:3], f"{vtt.name} missing `Language: ar` header"

    # Validate every SRT and VTT against template/scripts/captions.py
    parsed_by_name = {}
    for path in srt_files + vtt_files:
        is_en = ".en." in path.name
        is_short = "short" in path.name
        if is_en:
            # English tracks validate valid cue structure, monotonic timing, >=2-frame gap, and zero drift
            cues, _ = cap_mod.validate_file(
                path, max_cpl=64, max_cps=25.0, require_rtl_marks=False,
            )
            assert len(cues) > 0, f"{path.name} has 0 cues"
        else:
            max_cpl = 28 if is_short else 42
            cues, problems = cap_mod.validate_file(
                path, max_cpl=max_cpl, max_cps=20.0, require_rtl_marks=True,
            )
            assert len(cues) > 0, f"{path.name} has 0 cues"
            assert problems == [], f"{path.name} has {len(problems)} caption violations: {problems[:5]}"

        # Strictly monotonic, non-overlapping timestamps with >= 2-frame (0.083s) gap
        for i in range(len(cues)):
            assert cues[i]["start"] < cues[i]["end"], f"{path.name} cue {i + 1} non-positive duration"
            if i > 0:
                gap = cues[i]["start"] - cues[i - 1]["end"]
                assert gap >= 0.082, f"{path.name} cue {i}->{i + 1} gap {gap:.3f}s < 0.083s"

        parsed_by_name[path.name] = cues

    # SRT and VTT cue parity
    assert len(parsed_by_name["captions.ar.srt"]) == len(parsed_by_name["captions.ar.vtt"])
    assert len(parsed_by_name["captions_short.ar.srt"]) == len(parsed_by_name["captions_short.ar.vtt"])
    if "captions.en.srt" in parsed_by_name and "captions.en.vtt" in parsed_by_name:
        assert len(parsed_by_name["captions.en.srt"]) == len(parsed_by_name["captions.en.vtt"])
        assert len(parsed_by_name["captions.en.vtt"]) == len(parsed_by_name["captions.ar.vtt"])
        en_end = parsed_by_name["captions.en.vtt"][-1]["end"]
        ar_end = parsed_by_name["captions.ar.vtt"][-1]["end"]
        assert abs(en_end - ar_end) <= 0.1, (
            f"English VTT end drifted from Arabic VTT: en={en_end:.3f}s vs ar={ar_end:.3f}s"
        )

    # Zero timeline drift:
    # - Long-form captions align with canonical ~29:00 script timeline (~4,423 words, Ch14 at 28:03)
    long_end = parsed_by_name["captions.ar.srt"][-1]["end"]
    assert 1680.0 <= long_end <= 1920.0, (
        f"Long-form caption end drifted outside canonical 28:00-32:00 documentary window: {long_end:.1f}s"
    )
    assert long_end > 1683.0, (
        f"Long-form caption end ({long_end:.1f}s) must be strictly after Chapter 14 (28:03 = 1683s)"
    )
    # - Short-form captions match <= 55.0s Short duration
    short_end = parsed_by_name["captions_short.ar.srt"][-1]["end"]
    assert 20.0 <= short_end <= 55.0, (
        f"Short-form caption end outside canonical 20-55s window: {short_end:.1f}s"
    )
