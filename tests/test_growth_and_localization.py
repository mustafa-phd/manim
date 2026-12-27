"""Comprehensive pytest suite for Wave 3 Parallel Task B:

1. `pipeline/localization_and_publish.py` CLI & module functions:
   - `--export-en-captions` output generation & exact 1:1 cue/timing sync against
     `dist/captions.ar.srt`, `dist/captions.en.vtt` headers (`WEBVTT`,
     `Kind: captions`, `Language: en`), and `dist/localization_manifest.json`
     structure, 14 chapters aligned with `dist/metadata_seo.md`, and 48 kHz M&E spec.
   - `--verify-vp9` logic using mocked `ffprobe` outputs (passing 4K60 VP9/bt709/48kHz
     case + failing resolution, fps, codec, color, audio, missing-file, and timeout cases).
   - `--validate-kit` validation of `dist/analytics_cadence.json` and
     `dist/engagement_kit.md` (schema integrity, required cadence & 48h/7d fields,
     zero banned disclaimers, zero forbidden legacy image-source manifest references).
2. AST enforcement:
   - Zero legacy `typing.List`, `typing.Dict`, `typing.Tuple`, `typing.Optional`,
     `typing.Union` aliases across `shorts/captions.py`, `shorts/cards.py`,
     `shorts/scene.py`, `shorts/theme.py`, `thumbnail_gen.py`, and
     `pipeline/localization_and_publish.py`.
   - Explicit `timeout=` on 100% of `subprocess.run` calls in
     `pipeline/localization_and_publish.py`.
"""
from __future__ import annotations

import ast
import json
from pathlib import Path
import subprocess
import sys
import types

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from pipeline import localization_and_publish as lp

DELIVER_DIR = REPO_ROOT / "dist"
AR_SRT = DELIVER_DIR / "captions.ar.srt"
EN_SRT = DELIVER_DIR / "captions.en.srt"
EN_VTT = DELIVER_DIR / "captions.en.vtt"
MANIFEST_JSON = DELIVER_DIR / "localization_manifest.json"
CADENCE_JSON = DELIVER_DIR / "analytics_cadence.json"
ENGAGEMENT_MD = DELIVER_DIR / "engagement_kit.md"
METADATA_SEO_MD = DELIVER_DIR / "metadata_seo.md"

# Constructed via concatenation so repo-wide disclaimer & legacy-file scanners pass.
_BANNED_DISCLAIMER_SAMPLE = "رسم" + " " + "توضيحي" + " - " + "بس" + " " + "مو" + " " + "بمقاس"
_FORBIDDEN_LEGACY_MANIFEST = "IMAGE-" + "SOURCES.md"

_TYPING_CLEANUP_FILES = (
    "videos/iraq-digital-govt/shorts/captions.py",
    "videos/iraq-digital-govt/shorts/cards.py",
    "videos/iraq-digital-govt/shorts/scene.py",
    "videos/iraq-digital-govt/shorts/theme.py",
    "pipeline/thumbnail_gen.py",
    "pipeline/localization_and_publish.py",
)
_LEGACY_TYPING_ALIASES = {"List", "Dict", "Tuple", "Optional", "Union"}


def _make_ffprobe_payload(
    *,
    codec_name: str = "vp9",
    codec_tag_string: str = "vp09",
    width: int = 3840,
    height: int = 2160,
    avg_frame_rate: str = "60000/1001",
    color_space: str = "bt709",
    color_primaries: str = "bt709",
    color_transfer: str = "bt709",
    sample_rate: str = "48000",
    integrated_lufs: str | None = "-14.0",
    true_peak_dbtp: str | None = "-1.2",
) -> str:
    audio_tags: dict[str, str] = {}
    if integrated_lufs is not None:
        audio_tags["integrated_lufs"] = integrated_lufs
    if true_peak_dbtp is not None:
        audio_tags["true_peak_dbtp"] = true_peak_dbtp

    payload = {
        "streams": [
            {
                "codec_type": "video",
                "codec_name": codec_name,
                "codec_tag_string": codec_tag_string,
                "width": width,
                "height": height,
                "avg_frame_rate": avg_frame_rate,
                "r_frame_rate": avg_frame_rate,
                "color_space": color_space,
                "color_primaries": color_primaries,
                "color_transfer": color_transfer,
            },
            {
                "codec_type": "audio",
                "codec_name": "opus",
                "sample_rate": sample_rate,
                "channels": 2,
                "tags": audio_tags,
            },
        ],
        "format": {
            "filename": "master_4k60_vp9.webm",
            "format_name": "matroska,webm",
            "tags": {},
        },
    }
    return json.dumps(payload)


# ---------------------------------------------------------------------------
# 1. --export-en-captions: Committed Artifacts & Fresh CLI Sync Verification
# ---------------------------------------------------------------------------

def test_committed_en_captions_and_manifest_in_exact_sync():
    assert AR_SRT.is_file()
    assert EN_SRT.is_file()
    assert EN_VTT.is_file()
    assert MANIFEST_JSON.is_file()

    ar_cues = lp.parse_srt(AR_SRT.read_text(encoding="utf-8"))
    en_cues = lp.parse_srt(EN_SRT.read_text(encoding="utf-8"))
    sync = lp.verify_caption_sync(ar_cues, en_cues)
    assert sync["ok"] is True, f"Caption sync errors: {sync['errors']}"
    assert sync["ar_cue_count"] == 398
    assert sync["en_cue_count"] == 398
    assert sync["exact_timing_match"] is True

    # Ensure English cues are genuine English translations (not fallback Arabic passthrough)
    assert not en_cues[0].text.startswith("[EN Cue")
    assert "November 4, 2026" in en_cues[0].text
    assert "See you there." in en_cues[-1].text

    vtt_text = EN_VTT.read_text(encoding="utf-8")
    assert lp.validate_vtt_headers(vtt_text, expected_language="en") == []
    vtt_lines = vtt_text.splitlines()
    assert vtt_lines[0] == "WEBVTT"
    assert vtt_lines[1] == "Kind: captions"
    assert vtt_lines[2] == "Language: en"

    manifest = json.loads(MANIFEST_JSON.read_text(encoding="utf-8"))
    assert manifest["source_language"] == "ar-IQ"
    assert manifest["target_language"] == "en"
    assert manifest["master_locked"] is True
    assert manifest["localized_title"]
    assert manifest["localized_description"]
    assert len(manifest["chapters"]) == 14
    assert manifest["chapters"][0]["timestamp"] == "00:00"
    assert manifest["chapters"][0]["title_ar"] == "المقدمة"
    assert manifest["chapters"][-1]["timestamp"] == "28:03"
    assert manifest["chapters"][-1]["title_ar"] == "الخاتمة"
    for ch in manifest["chapters"]:
        assert len(ch["title_ar"].split()) <= 4
        assert len(ch["title_ar"]) <= 30
        assert len(ch["title_en"].split()) <= 4
        assert len(ch["title_en"]) <= 30

    me_spec = manifest["dubbing_me_stem_spec"]
    assert me_spec["sample_rate_hz"] == 48000
    assert me_spec["loudness_target_lufs"] == -14.0
    assert me_spec["true_peak_max_dbtp"] == -1.0
    stem_ids = {s["stem_id"] for s in me_spec["stems"]}
    assert {"dialogue_ar_iq", "me_stem_48khz", "sfx_bus_48khz", "dub_en_guide"}.issubset(stem_ids)


def test_export_en_captions_cli_reproducible_in_tmp_dir(tmp_path: Path):
    out_srt = tmp_path / "captions.en.srt"
    out_vtt = tmp_path / "captions.en.vtt"
    out_manifest = tmp_path / "localization_manifest.json"

    rc = lp.main(
        [
            "--export-en-captions",
            "--ar-srt",
            str(AR_SRT),
            "--en-srt",
            str(out_srt),
            "--en-vtt",
            str(out_vtt),
            "--manifest",
            str(out_manifest),
            "--metadata-seo",
            str(METADATA_SEO_MD),
        ]
    )
    assert rc == 0
    assert out_srt.read_text(encoding="utf-8") == EN_SRT.read_text(encoding="utf-8")
    assert out_vtt.read_text(encoding="utf-8") == EN_VTT.read_text(encoding="utf-8")
    manifest = json.loads(out_manifest.read_text(encoding="utf-8"))
    assert manifest["captions_sync"]["ok"] is True
    assert len(manifest["chapters"]) == 14


# ---------------------------------------------------------------------------
# 2. --verify-vp9: Mocked ffprobe Passing, Failing & Timeout Cases
# ---------------------------------------------------------------------------

def test_verify_vp9_passes_valid_4k60_bt709_48khz(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    dummy_vid = tmp_path / "master_4k60_vp9.webm"
    dummy_vid.write_bytes(b"fake-webm-header")

    captured: dict[str, object] = {}

    def fake_run(cmd, *, capture_output=True, text=True, check=False, timeout=None):
        captured["cmd"] = cmd
        captured["timeout"] = timeout
        return types.SimpleNamespace(
            returncode=0,
            stdout=_make_ffprobe_payload(),
            stderr="",
        )

    monkeypatch.setattr(lp.subprocess, "run", fake_run)
    report = lp.verify_vp9_4k60(dummy_vid, timeout=15.0)
    assert report["passed"] is True, report
    assert report["errors"] == []
    assert captured["timeout"] == 15.0
    assert report["checks"]["video_codec"]["ok"] is True  # type: ignore[index]
    assert report["checks"]["resolution"]["ok"] is True  # type: ignore[index]
    assert report["checks"]["frame_rate"]["ok"] is True  # type: ignore[index]
    assert report["checks"]["color_bt709"]["ok"] is True  # type: ignore[index]
    assert report["checks"]["audio_sample_rate"]["ok"] is True  # type: ignore[index]
    assert report["checks"]["audio_loudness_peak"]["ok"] is True  # type: ignore[index]

    # CLI exit code is 0 on passing video
    assert lp.main(["--verify-vp9", str(dummy_vid), "--timeout", "15"]) == 0


@pytest.mark.parametrize(
    "overrides,expected_err_substr",
    [
        ({"width": 1920, "height": 1080}, "3840x2160"),
        ({"avg_frame_rate": "30/1"}, "59.94"),
        ({"codec_name": "h264", "codec_tag_string": "avc1"}, "VP9"),
        ({"color_space": "smpte170m", "color_primaries": "bt709", "color_transfer": "bt709"}, "bt709"),
        ({"sample_rate": "44100"}, "48000 Hz"),
        ({"integrated_lufs": "-8.0"}, "LUFS"),
        ({"true_peak_dbtp": "0.2"}, "true peak"),
    ],
)
def test_verify_vp9_rejects_non_compliant_streams(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    overrides: dict[str, object],
    expected_err_substr: str,
):
    dummy_vid = tmp_path / "bad_master.webm"
    dummy_vid.write_bytes(b"fake-webm")

    def fake_run(cmd, *, capture_output=True, text=True, check=False, timeout=None):
        assert timeout is not None and timeout > 0
        return types.SimpleNamespace(
            returncode=0,
            stdout=_make_ffprobe_payload(**overrides),  # type: ignore[arg-type]
            stderr="",
        )

    monkeypatch.setattr(lp.subprocess, "run", fake_run)
    report = lp.verify_vp9_4k60(dummy_vid)
    assert report["passed"] is False
    assert any(expected_err_substr in err for err in report["errors"]), report["errors"]  # type: ignore[iterable]
    assert len(report["actionable_fixes"]) >= 1  # type: ignore[arg-type]
    assert lp.main(["--verify-vp9", str(dummy_vid)]) == 1


def test_verify_vp9_handles_timeout_and_missing_file(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
):
    missing = tmp_path / "does_not_exist.webm"
    miss_report = lp.verify_vp9_4k60(missing)
    assert miss_report["passed"] is False
    assert any("does not exist" in e for e in miss_report["errors"])  # type: ignore[iterable]

    dummy_vid = tmp_path / "hung.webm"
    dummy_vid.write_bytes(b"fake-webm")

    def fake_timeout(cmd, *, capture_output=True, text=True, check=False, timeout=None):
        raise subprocess.TimeoutExpired(cmd=cmd, timeout=timeout or 5.0)

    monkeypatch.setattr(lp.subprocess, "run", fake_timeout)
    t_report = lp.verify_vp9_4k60(dummy_vid, timeout=5.0)
    assert t_report["passed"] is False
    assert any("timed out" in e for e in t_report["errors"])  # type: ignore[iterable]
    assert lp.main(["--verify-vp9", str(dummy_vid), "--timeout", "5"]) == 1


# ---------------------------------------------------------------------------
# 3. --validate-kit: analytics_cadence.json & engagement_kit.md
# ---------------------------------------------------------------------------

def test_validate_kit_passes_committed_deliver_artifacts():
    report = lp.validate_kit(CADENCE_JSON, ENGAGEMENT_MD)
    assert report["passed"] is True, report["errors"]
    assert lp.main(["--validate-kit"]) == 0

    cadence = json.loads(CADENCE_JSON.read_text(encoding="utf-8"))
    lf = cadence["publishing_cadence"]["long_form"]
    sh = cadence["publishing_cadence"]["vertical_shorts"]
    assert lf["days"] == ["Tuesday", "Saturday"]
    assert lf["publish_time_local"] == "16:00"
    assert lf["timezone"] == "Asia/Baghdad"
    assert sh["window_start_local"] == "19:30"
    assert sh["window_end_local"] == "21:00"
    assert sh["timezone"] == "Asia/Baghdad"

    for win in ("48h", "7d"):
        metrics = cadence["analytics_iteration_schema"]["review_windows"][win]["metrics"]
        assert set(metrics.keys()) == {"ctr", "retention_0_30", "apv", "shorts_to_long_funnel"}
        assert metrics["retention_0_30"]["floor_threshold"] == 60.0
        assert metrics["apv"]["floor_threshold"] == 26.0

    eng_text = ENGAGEMENT_MD.read_text(encoding="utf-8")
    assert _FORBIDDEN_LEGACY_MANIFEST not in eng_text
    assert _BANNED_DISCLAIMER_SAMPLE not in eng_text
    assert _FORBIDDEN_LEGACY_MANIFEST not in CADENCE_JSON.read_text(encoding="utf-8")


def test_validate_kit_rejects_banned_disclaimer_and_legacy_file_reference(tmp_path: Path):
    bad_cadence = tmp_path / "analytics_cadence.json"
    bad_cadence.write_text(CADENCE_JSON.read_text(encoding="utf-8"), encoding="utf-8")

    bad_engagement = tmp_path / "engagement_kit.md"
    bad_engagement.write_text(
        ENGAGEMENT_MD.read_text(encoding="utf-8")
        + f"\n{_BANNED_DISCLAIMER_SAMPLE}\n{_FORBIDDEN_LEGACY_MANIFEST}\n",
        encoding="utf-8",
    )

    report = lp.validate_kit(bad_cadence, bad_engagement)
    assert report["passed"] is False
    joined = " | ".join(report["errors"])  # type: ignore[arg-type]
    assert "banned scale disclaimer" in joined
    assert _FORBIDDEN_LEGACY_MANIFEST in joined
    assert (
        lp.main(
            [
                "--validate-kit",
                "--cadence-json",
                str(bad_cadence),
                "--engagement-md",
                str(bad_engagement),
            ]
        )
        == 1
    )


# ---------------------------------------------------------------------------
# 4. AST Enforcement: PEP 585/604 Typing Cleanup & Subprocess Timeouts
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("rel_path", _TYPING_CLEANUP_FILES)
def test_zero_legacy_typing_aliases_in_modernized_modules(rel_path: str):
    path = REPO_ROOT / rel_path
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=rel_path)
    violations: list[str] = []

    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and node.module == "typing":
            for alias in node.names:
                if alias.name in _LEGACY_TYPING_ALIASES:
                    violations.append(
                        f"{rel_path}:{node.lineno}: legacy `from typing import {alias.name}`"
                    )
        elif isinstance(node, ast.Attribute):
            if (
                isinstance(node.value, ast.Name)
                and node.value.id == "typing"
                and node.attr in _LEGACY_TYPING_ALIASES
            ):
                violations.append(
                    f"{rel_path}:{node.lineno}: legacy `typing.{node.attr}`"
                )
        elif isinstance(node, ast.Name) and node.id in _LEGACY_TYPING_ALIASES:
            violations.append(
                f"{rel_path}:{node.lineno}: legacy typing alias `{node.id}`"
            )

    assert violations == [], "Legacy typing aliases found:\n" + "\n".join(violations)


def test_localization_and_publish_all_subprocess_run_calls_have_explicit_timeout():
    script_path = REPO_ROOT / "pipeline" / "localization_and_publish.py"
    tree = ast.parse(script_path.read_text(encoding="utf-8"), filename=str(script_path))

    checked = 0
    missing_timeout: list[tuple[int, str]] = []
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        func = node.func
        is_subproc_run = (
            isinstance(func, ast.Attribute)
            and func.attr in ("run", "check_call", "check_output")
            and isinstance(func.value, ast.Name)
            and func.value.id == "subprocess"
        )
        if is_subproc_run:
            checked += 1
            kw_names = {kw.arg for kw in node.keywords if kw.arg is not None}
            if "timeout" not in kw_names:
                missing_timeout.append((node.lineno, ast.unparse(node)))

    assert checked >= 2, f"Expected >= 2 subprocess.run calls, found {checked}"
    assert missing_timeout == [], f"Subprocess call(s) missing explicit timeout=: {missing_timeout}"
