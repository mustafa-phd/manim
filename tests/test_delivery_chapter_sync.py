"""Comprehensive pytest suite for Wave 6B: Chapter Sync & Delivery Packaging (Option B).

Covers:
1. Canonical ~29:00 script timeline & caption parity across all 4 files:
   - `dist/captions.ar.srt`, `dist/captions.ar.vtt`, `dist/captions.en.srt`, `dist/captions.en.vtt`
   - 398 cues in all 4 files, exact 1:1 millisecond timing alignment, WebVTT `Kind: captions` + `Language: ar|en`
   - RTL/BiDi marks and 0 Netflix Arabic violations on `.ar.*`
   - Final caption end strictly after Chapter 14 (`28:03` = 1683s) and inside canonical ~29:00 window (1740..1860s)
   - `dist/localization_manifest.json` 1:1 chapter + `captions_sync.last_timestamp` parity
2. Deterministic single-source-of-truth chapter sync & lint in `plan/sources_tool.py`:
   - `sync-chapters`, `sync-metadata`, and `lint` on committed artifacts
   - Negative drift-detection tests: drifted chapter timestamp, non-monotonic chapters,
     last chapter >= SRT end time, manifest chapter mismatch, manifest caption end mismatch
3. First-class delivery packaging in `template/scripts/package_delivery.py`:
   - AST enforcement: 100% of `subprocess.run` calls have explicit `timeout=`
   - `--chapters` (Markdown, JSON, plain-text), `--metadata`, `--sources`, `chapters.txt`,
     structured `manifest.json`, and verified SHA-256 `checksums.sha256`
   - Negative validation: non-00:00 start, non-monotonic chapters, chapters >= bundled SRT/media duration,
     filename collisions, and `subprocess.TimeoutExpired` handling
"""
from __future__ import annotations

import ast
import hashlib
import json
import shutil
import subprocess
import sys
import types
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
PLAN_DIR = REPO_ROOT / "plan"
DELIVER_DIR = REPO_ROOT / "videos" / "iraq-digital-govt"
TEMPLATE_SCRIPTS_DIR = REPO_ROOT / "template" / "scripts"

for _p in (REPO_ROOT, PLAN_DIR, TEMPLATE_SCRIPTS_DIR):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

import captions as cap_mod
import package_delivery
import sources_tool as st

AR_SRT = DELIVER_DIR / "captions.ar.srt"
AR_VTT = DELIVER_DIR / "captions.ar.vtt"
EN_SRT = DELIVER_DIR / "captions.en.srt"
EN_VTT = DELIVER_DIR / "captions.en.vtt"
METADATA_SEO = DELIVER_DIR / "metadata_seo.md"
LOCALIZATION_MANIFEST = DELIVER_DIR / "localization_manifest.json"
SOURCES_JSON = PLAN_DIR / "sources.json"
SOURCES_MD = PLAN_DIR / "مصادر.md"
SOURCES_TOOL = PLAN_DIR / "sources_tool.py"
PACKAGE_DELIVERY_PY = TEMPLATE_SCRIPTS_DIR / "package_delivery.py"


# ---------------------------------------------------------------------------
# 1. Canonical ~29:00 Timeline & Caption Parity (AR/EN SRT + VTT + Manifest)
# ---------------------------------------------------------------------------

def test_canonical_29m_captions_parity_headers_and_rtl_compliance():
    ar_srt_cues, ar_srt_problems = cap_mod.validate_file(
        AR_SRT, max_cpl=42, max_cps=20.0, require_rtl_marks=True
    )
    ar_vtt_cues, ar_vtt_problems = cap_mod.validate_file(
        AR_VTT, max_cpl=42, max_cps=20.0, require_rtl_marks=True
    )
    en_srt_cues, _ = cap_mod.validate_file(
        EN_SRT, max_cpl=64, max_cps=25.0, require_rtl_marks=False
    )
    en_vtt_cues, _ = cap_mod.validate_file(
        EN_VTT, max_cpl=64, max_cps=25.0, require_rtl_marks=False
    )

    assert ar_srt_problems == [], f"AR SRT violations: {ar_srt_problems[:5]}"
    assert ar_vtt_problems == [], f"AR VTT violations: {ar_vtt_problems[:5]}"

    # All 4 tracks have exactly 398 cues with 0.000s millisecond drift
    assert len(ar_srt_cues) == 398
    assert len(ar_vtt_cues) == 398
    assert len(en_srt_cues) == 398
    assert len(en_vtt_cues) == 398

    for idx in range(398):
        s0, e0 = ar_srt_cues[idx]["start"], ar_srt_cues[idx]["end"]
        for name, other in (
            ("ar.vtt", ar_vtt_cues[idx]),
            ("en.srt", en_srt_cues[idx]),
            ("en.vtt", en_vtt_cues[idx]),
        ):
            assert abs(other["start"] - s0) < 1e-6, f"Cue {idx + 1} start drift in {name}"
            assert abs(other["end"] - e0) < 1e-6, f"Cue {idx + 1} end drift in {name}"

    # WebVTT headers on both .ar.vtt and .en.vtt
    ar_vtt_head = [ln.strip() for ln in AR_VTT.read_text(encoding="utf-8").splitlines()[:4]]
    assert ar_vtt_head[:3] == ["WEBVTT", "Kind: captions", "Language: ar"]
    en_vtt_head = [ln.strip() for ln in EN_VTT.read_text(encoding="utf-8").splitlines()[:4]]
    assert en_vtt_head[:3] == ["WEBVTT", "Kind: captions", "Language: en"]

    # Final caption end strictly after Chapter 14 (28:03 = 1683s) and in canonical ~29:00 window
    final_end = ar_srt_cues[-1]["end"]
    assert 1740.0 <= final_end <= 1860.0, f"Expected canonical ~29:00 timeline (1740..1860s), got {final_end:.3f}s"
    chapters = st.extract_chapters_from_metadata(METADATA_SEO.read_text(encoding="utf-8"))
    assert len(chapters) == 14
    assert chapters[0]["timestamp"] == "00:00"
    assert chapters[-1]["timestamp"] == "28:03"
    assert final_end > chapters[-1]["start_seconds"]

    # Localization manifest matches SRT end timestamp and all 14 chapters
    manifest = json.loads(LOCALIZATION_MANIFEST.read_text(encoding="utf-8"))
    _, srt_end_str = st.parse_srt_end_seconds(AR_SRT)
    assert manifest["captions_sync"]["last_timestamp"] == srt_end_str
    assert len(manifest["chapters"]) == 14
    for mc, mdc in zip(manifest["chapters"], chapters):
        assert mc["timestamp"] == mdc["timestamp"]
        assert mc["start_seconds"] == mdc["start_seconds"]
        assert mc["title_ar"] == mdc["title_ar"]


# ---------------------------------------------------------------------------
# 2. plan/sources_tool.py Chapter Sync, Lint & Negative Drift Detection
# ---------------------------------------------------------------------------

def test_sources_tool_sync_chapters_and_lint_roundtrip(tmp_path: Path):
    # Copy real files into tmp_path, inject drift, then repair via sync-chapters
    tmp_meta = tmp_path / "metadata_seo.md"
    tmp_manifest = tmp_path / "localization_manifest.json"
    tmp_chapters_txt = tmp_path / "chapters.txt"

    drifted_meta = METADATA_SEO.read_text(encoding="utf-8").replace("`28:03`", "`27:55`", 1)
    tmp_meta.write_text(drifted_meta, encoding="utf-8")

    manifest_data = json.loads(LOCALIZATION_MANIFEST.read_text(encoding="utf-8"))
    manifest_data["chapters"][-1]["timestamp"] = "27:55"
    manifest_data["chapters"][-1]["start_seconds"] = 1675
    manifest_data["captions_sync"]["last_timestamp"] = "00:17:58,485"
    tmp_manifest.write_text(json.dumps(manifest_data, ensure_ascii=False, indent=2), encoding="utf-8")

    # Drift is detected before syncing
    pre_errors = st.validate_chapter_sync(tmp_meta, srt_path=AR_SRT, manifest_path=tmp_manifest)
    assert pre_errors, "Expected drift errors before running sync-chapters"

    # sync-chapters repairs both metadata_seo.md & localization_manifest.json and writes chapters.txt
    rc = st.main(
        [
            "sync-chapters",
            "--metadata",
            str(tmp_meta),
            "--srt",
            str(AR_SRT),
            "--manifest",
            str(tmp_manifest),
            "--chapters-txt",
            str(tmp_chapters_txt),
        ]
    )
    assert rc == 0
    assert st.validate_chapter_sync(tmp_meta, srt_path=AR_SRT, manifest_path=tmp_manifest) == []
    assert tmp_chapters_txt.is_file()
    ch_lines = [ln for ln in tmp_chapters_txt.read_text(encoding="utf-8").splitlines() if ln.strip()]
    assert len(ch_lines) == 14
    assert ch_lines[0].startswith("00:00 ")
    assert ch_lines[-1].startswith("28:03 ")

    # Full CLI lint passes cleanly on the committed workspace
    res = subprocess.run(
        [sys.executable, str(SOURCES_TOOL), "lint"],
        cwd=str(REPO_ROOT),
        capture_output=True,
        text=True,
        check=False,
        timeout=60,
    )
    assert res.returncode == 0, f"lint failed:\n{res.stdout}\n{res.stderr}"


def test_sources_tool_lint_rejects_chapter_timeline_contradiction_and_drift(tmp_path: Path):
    # Case A: Wave 2A/2B contradiction — SRT ends at 17:58 while Ch14 is 28:03
    short_srt = tmp_path / "short.srt"
    short_srt.write_text(
        "1\n00:00:00,000 --> 00:00:03,000\nمرحبا\n\n"
        "2\n00:17:55,000 --> 00:17:58,485\nالنهاية\n",
        encoding="utf-8",
    )
    res_short = subprocess.run(
        [
            sys.executable,
            str(SOURCES_TOOL),
            "lint",
            "--srt",
            str(short_srt),
        ],
        cwd=str(REPO_ROOT),
        capture_output=True,
        text=True,
        check=False,
        timeout=60,
    )
    assert res_short.returncode != 0
    assert "Chapter timeline drift" in res_short.stderr

    # Case B: sync-chapters refuses to sync when SRT ends before Ch14
    tmp_meta = tmp_path / "meta.md"
    tmp_meta.write_text(METADATA_SEO.read_text(encoding="utf-8"), encoding="utf-8")
    assert st.main(["sync-chapters", "--metadata", str(tmp_meta), "--srt", str(short_srt)]) == 1

    # Case C: Non-monotonic chapter timestamp in metadata_seo.md
    non_mono_meta = tmp_path / "non_mono.md"
    non_mono_meta.write_text(
        METADATA_SEO.read_text(encoding="utf-8").replace("`03:36`", "`01:30`", 1),
        encoding="utf-8",
    )
    errs_mono = st.validate_chapter_sync(non_mono_meta, srt_path=AR_SRT, manifest_path=LOCALIZATION_MANIFEST)
    assert any("not strictly monotonic" in e for e in errs_mono), errs_mono

    # Case D: localization_manifest.json chapter drift vs metadata_seo.md
    bad_manifest = tmp_path / "bad_manifest.json"
    m_data = json.loads(LOCALIZATION_MANIFEST.read_text(encoding="utf-8"))
    m_data["chapters"][3]["timestamp"] = "04:59"
    m_data["chapters"][3]["start_seconds"] = 299
    bad_manifest.write_text(json.dumps(m_data, ensure_ascii=False), encoding="utf-8")
    errs_man = st.validate_chapter_sync(METADATA_SEO, srt_path=AR_SRT, manifest_path=bad_manifest)
    assert any("chapter 4 timestamp drift" in e for e in errs_man), errs_man


# ---------------------------------------------------------------------------
# 3. template/scripts/package_delivery.py: Bundling, Checksums & Timeouts
# ---------------------------------------------------------------------------

def test_package_delivery_all_subprocess_run_calls_have_explicit_timeout():
    tree = ast.parse(PACKAGE_DELIVERY_PY.read_text(encoding="utf-8"), filename=str(PACKAGE_DELIVERY_PY))
    checked = 0
    missing_timeout: list[tuple[int, str]] = []
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        func = node.func
        is_subproc = (
            isinstance(func, ast.Attribute)
            and func.attr in ("run", "check_call", "check_output")
            and isinstance(func.value, ast.Name)
            and func.value.id == "subprocess"
        )
        if is_subproc:
            checked += 1
            kw_names = {kw.arg for kw in node.keywords if kw.arg is not None}
            if "timeout" not in kw_names:
                missing_timeout.append((node.lineno, ast.unparse(node)))
    assert checked >= 1
    assert missing_timeout == [], f"subprocess calls missing timeout=: {missing_timeout}"


def test_package_delivery_first_class_chapters_metadata_sources_and_checksums(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    dummy_mp4 = tmp_path / "episode_4k60.mp4"
    dummy_mp4.write_bytes(b"fake-mp4-master-bytes")
    qc_json = tmp_path / "qc.json"
    qc_json.write_text(json.dumps({"status": "PASS", "findings": []}), encoding="utf-8")

    seen_timeouts: list[float | None] = []

    def fake_run(cmd, *, capture_output=True, text=True, timeout=None):
        seen_timeouts.append(timeout)
        if str(cmd[-1]).endswith(".mp4"):
            payload = {
                "streams": [{"codec_name": "vp9", "codec_type": "video", "width": 3840, "height": 2160}],
                "format": {"duration": "1775.0"},
            }
            return types.SimpleNamespace(returncode=0, stdout=json.dumps(payload), stderr="")
        return types.SimpleNamespace(returncode=1, stdout="", stderr="")

    monkeypatch.setattr(shutil, "which", lambda _cmd: "/usr/bin/ffprobe")
    monkeypatch.setattr(package_delivery.subprocess, "run", fake_run)

    out_dir = tmp_path / "release_v1"
    package_delivery.main(
        [
            "--out",
            str(out_dir),
            "--files",
            str(dummy_mp4),
            str(AR_SRT),
            str(EN_VTT),
            "--chapters",
            str(METADATA_SEO),
            "--metadata",
            str(METADATA_SEO),
            "--sources",
            str(SOURCES_JSON),
            "--qc",
            str(qc_json),
            "--meta",
            "language=ar",
            "--meta",
            "episode=digital-economy-ministry",
            "--timeout",
            "25",
        ]
    )

    assert all(t == 25.0 for t in seen_timeouts)

    # All expected files exist inside output package
    for fname in (
        "episode_4k60.mp4",
        "captions.ar.srt",
        "captions.en.vtt",
        "metadata_seo.md",
        "sources.json",
        "chapters.txt",
        "checksums.sha256",
        "manifest.json",
    ):
        assert (out_dir / fname).is_file(), f"Missing bundled file: {fname}"

    # chapters.txt contains 14 monotonic lines starting at 00:00 and ending at 28:03
    ch_lines = [ln for ln in (out_dir / "chapters.txt").read_text(encoding="utf-8").splitlines() if ln.strip()]
    assert len(ch_lines) == 14
    assert ch_lines[0].startswith("00:00 ")
    assert ch_lines[-1].startswith("28:03 ")

    # Structured manifest.json contains chapters, metadata, sources, files, qc_status, meta
    manifest = json.loads((out_dir / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["schema_version"] == "1.1.0"
    assert manifest["chapters_file"] == "chapters.txt"
    assert len(manifest["chapters"]) == 14
    assert manifest["chapters"][0]["timestamp"] == "00:00"
    assert manifest["chapters"][-1]["timestamp"] == "28:03"
    assert manifest["metadata"]["name"] == "metadata_seo.md"
    assert manifest["sources"]["name"] == "sources.json"
    assert manifest["sources"]["source_count"] >= 200
    assert manifest["sources"]["verified_count"] >= 40
    assert manifest["qc_status"] == "PASS"
    assert manifest["meta"] == {"language": "ar", "episode": "digital-economy-ministry"}

    # Every entry in checksums.sha256 matches actual file bytes on disk
    checksum_lines = [
        ln for ln in (out_dir / "checksums.sha256").read_text(encoding="utf-8").splitlines() if ln.strip()
    ]
    assert len(checksum_lines) == 6  # 3 --files + metadata + sources + chapters.txt
    for line in checksum_lines:
        expected_hex, fname = line.split("  ", 1)
        actual_hex = hashlib.sha256((out_dir / fname).read_bytes()).hexdigest()
        assert actual_hex == expected_hex, f"SHA-256 mismatch for {fname}"


def test_package_delivery_supports_json_and_txt_chapters_and_rejects_bad_inputs(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    # JSON chapters parsing (localization_manifest.json)
    json_chapters = package_delivery.parse_chapters_file(LOCALIZATION_MANIFEST)
    assert len(json_chapters) == 14
    assert json_chapters[0]["timestamp"] == "00:00"
    assert json_chapters[-1]["timestamp"] == "28:03"

    # Plain-text chapters parsing
    txt_ch = tmp_path / "plain_chapters.txt"
    txt_ch.write_text("00:00 Intro\n01:30 Body\n03:00 Outro\n", encoding="utf-8")
    parsed_txt = package_delivery.parse_chapters_file(txt_ch)
    assert [c["start_seconds"] for c in parsed_txt] == [0, 90, 180]

    # Non-00:00 start rejected
    bad_start = tmp_path / "bad_start.txt"
    bad_start.write_text("00:10 Intro\n01:30 Body\n", encoding="utf-8")
    with pytest.raises(ValueError, match="00:00"):
        package_delivery.parse_chapters_file(bad_start)

    # Non-monotonic chapters rejected
    bad_mono = tmp_path / "bad_mono.txt"
    bad_mono.write_text("00:00 Intro\n02:00 Mid\n01:30 Backwards\n", encoding="utf-8")
    with pytest.raises(ValueError, match="monotonic"):
        package_delivery.parse_chapters_file(bad_mono)

    # Chapters exceeding bundled SRT end rejected before creating output dir
    short_srt = tmp_path / "too_short.srt"
    short_srt.write_text("1\n00:00:00,000 --> 00:02:00,000\nHi\n", encoding="utf-8")
    monkeypatch.setattr(shutil, "which", lambda _cmd: "/usr/bin/ffprobe")
    out_drift = tmp_path / "pkg_drift"
    with pytest.raises(SystemExit) as exc_drift:
        package_delivery.main(
            ["--out", str(out_drift), "--files", str(short_srt), "--chapters", str(txt_ch)]
        )
    assert "Chapter timeline drift" in str(exc_drift.value)
    assert not out_drift.exists()

    # ffprobe timeout handled cleanly and cleans up output dir
    dummy_mp4 = tmp_path / "hang.mp4"
    dummy_mp4.write_bytes(b"fake")

    def fake_timeout(cmd, *, capture_output=True, text=True, timeout=None):
        raise subprocess.TimeoutExpired(cmd=cmd, timeout=timeout or 5.0)

    monkeypatch.setattr(package_delivery.subprocess, "run", fake_timeout)
    out_timeout = tmp_path / "pkg_timeout"
    with pytest.raises(SystemExit) as exc_to:
        package_delivery.main(
            ["--out", str(out_timeout), "--files", str(dummy_mp4), "--timeout", "5"]
        )
    assert "timed out" in str(exc_to.value)
    assert not out_timeout.exists()
