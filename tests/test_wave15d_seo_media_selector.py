"""Wave 15D unit tests: 8K60/1080p60 pre-upload gate, Facebook 1080p60 publishing kit,
SEO/chapters/sources/captions hygiene, and media_selector concurrency/DNS/preflight/multi-domain.
"""

from __future__ import annotations

import concurrent.futures
import json
import re
import socket
import subprocess
import sys
import time
from pathlib import Path
from types import SimpleNamespace
from urllib.parse import parse_qs, urlparse

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from pipeline import localization_and_publish as lap  # noqa: E402
from pipeline import media_selector  # noqa: E402
from plan import sources_tool  # noqa: E402


# ---------------------------------------------------------------------------
# 1. Canonical 8K60 YouTube H.264 & 1080p60 Facebook H.264 pre-upload gate
# ---------------------------------------------------------------------------


def _fake_ffprobe_payload(
    *,
    width: int,
    height: int,
    codec_name: str,
    fps: str = "60/1",
    color_primaries: str = "bt709",
    color_transfer: str = "bt709",
    color_space: str = "bt709",
    sample_rate: str = "48000",
    audio_codec: str = "aac",
) -> dict:
    return {
        "streams": [
            {
                "codec_type": "video",
                "codec_name": codec_name,
                "width": width,
                "height": height,
                "r_frame_rate": fps,
                "color_primaries": color_primaries,
                "color_transfer": color_transfer,
                "color_space": color_space,
            },
            {
                "codec_type": "audio",
                "codec_name": audio_codec,
                "sample_rate": sample_rate,
            },
        ]
    }


def _mock_probe_runner(payload: dict):
    def _runner(cmd, **kwargs):
        return SimpleNamespace(returncode=0, stdout=json.dumps(payload), stderr="")

    return _runner


def test_verify_master_export_youtube_8k60_h264_passes(tmp_path, monkeypatch):
    video = tmp_path / "iraq_digital_economy_youtube_8k60.mp4"
    video.write_bytes(b"fake-8k60-mp4")
    payload = _fake_ffprobe_payload(width=7680, height=4320, codec_name="h264")
    monkeypatch.setattr(lap.subprocess, "run", _mock_probe_runner(payload))

    res = lap.verify_master_export(video, profile="auto")
    assert res["passed"] is True
    assert res["profile"] == "youtube-8k60"
    assert res["checks"]["resolution"]["actual"] == "7680x4320"
    assert res["checks"]["video_codec"]["actual"] == "h264"
    assert res["checks"]["frame_rate"]["actual"] == pytest.approx(60.0)
    assert res["checks"]["audio_sample_rate"]["actual_hz"] == 48000
    assert res["errors"] == []

    # Backward-compatible verify_vp9_4k60 wrapper also passes canonical 8K60 H.264
    res_compat = lap.verify_vp9_4k60(video)
    assert res_compat["passed"] is True
    assert res_compat["profile"] == "youtube-8k60"


def test_verify_master_export_facebook_1080p60_h264_passes(tmp_path, monkeypatch):
    video = tmp_path / "iraq_digital_economy_facebook_1080p60.mp4"
    video.write_bytes(b"fake-1080p60-mp4")
    payload = _fake_ffprobe_payload(width=1920, height=1080, codec_name="h264")
    monkeypatch.setattr(lap.subprocess, "run", _mock_probe_runner(payload))

    res = lap.verify_master_export(video, profile="auto")
    assert res["passed"] is True
    assert res["profile"] == "facebook-1080p60"
    assert res["checks"]["resolution"]["actual"] == "1920x1080"
    assert res["checks"]["video_codec"]["actual"] == "h264"
    assert res["errors"] == []


def test_verify_master_export_legacy_4k60_vp9_still_passes(tmp_path, monkeypatch):
    video = tmp_path / "legacy_4k60.webm"
    video.write_bytes(b"fake-vp9-webm")
    payload = _fake_ffprobe_payload(
        width=3840, height=2160, codec_name="vp9", audio_codec="opus"
    )
    monkeypatch.setattr(lap.subprocess, "run", _mock_probe_runner(payload))

    res = lap.verify_vp9_4k60(video)
    assert res["passed"] is True
    assert res["profile"] == "youtube-4k60-vp9"
    assert res["errors"] == []


def test_verify_master_export_rejects_bad_resolution_codec_and_color(tmp_path, monkeypatch):
    video = tmp_path / "bad_export.mp4"
    video.write_bytes(b"fake-bad-mp4")
    payload = _fake_ffprobe_payload(
        width=1280,
        height=720,
        codec_name="mpeg4",
        fps="30/1",
        color_primaries="bt601",
        color_transfer="bt601",
        color_space="bt601",
        sample_rate="44100",
    )
    monkeypatch.setattr(lap.subprocess, "run", _mock_probe_runner(payload))

    res = lap.verify_master_export(video, profile="youtube-8k60")
    assert res["passed"] is False
    joined = " | ".join(res["errors"])
    assert "7680x4320" in joined
    assert "h264" in joined
    assert "60" in joined
    assert "bt709" in joined
    assert "48000 Hz" in joined


# ---------------------------------------------------------------------------
# 2. Publishing kit: Facebook 1080p60 (16:9), zero Shorts/9:16, SEO & captions
# ---------------------------------------------------------------------------


def test_publishing_kit_has_facebook_1080p60_and_zero_vertical_shorts():
    meta_text = (REPO_ROOT / "videos" / "iraq-digital-govt" / "metadata_seo.md").read_text(encoding="utf-8")
    kit_text = (REPO_ROOT / "videos" / "iraq-digital-govt" / "engagement_kit.md").read_text(encoding="utf-8")
    cadence = json.loads((REPO_ROOT / "videos" / "iraq-digital-govt" / "analytics_cadence.json").read_text(encoding="utf-8"))
    cadence_text = json.dumps(cadence, ensure_ascii=False)

    # Canonical 8K60 YouTube + 1080p60 Facebook references present
    assert "8K60 H.264" in meta_text
    assert "1080p60" in meta_text
    assert "1080p60" in kit_text
    assert "facebook_1080p60_publish_checklist" in cadence
    fb_chk = cadence["facebook_1080p60_publish_checklist"]
    assert fb_chk["platform"] == "Facebook"
    assert fb_chk["aspect_ratio"] == "16:9"
    assert fb_chk["export_profile"] == "facebook-1080p60"
    assert len(fb_chk["required_steps"]) >= 3

    # Zero vertical Shorts / 9:16 references across all publishing artifacts
    forbidden_re = re.compile(r"\b(?:shorts|reels|9:16|1080x1920|1080×1920|vertical\s+video)\b", re.IGNORECASE)
    for name, content in (
        ("dist/metadata_seo.md", meta_text),
        ("dist/engagement_kit.md", kit_text),
        ("dist/analytics_cadence.json", cadence_text),
    ):
        assert not forbidden_re.search(content), f"Found forbidden vertical/Shorts reference in {name}"


def test_metadata_chapters_timestamps_concise_and_hygiene():
    meta_text = (REPO_ROOT / "videos" / "iraq-digital-govt" / "metadata_seo.md").read_text(encoding="utf-8")
    kit_text = (REPO_ROOT / "videos" / "iraq-digital-govt" / "engagement_kit.md").read_text(encoding="utf-8")

    # Chapter 9 (18:02) and Chapter 14 (27:07) fixed; all 14 chapter labels concise (1-4 words)
    assert "18:02" in meta_text
    assert "27:07" in meta_text
    assert len(sources_tool.CANONICAL_CHAPTERS) == 14
    assert sources_tool.CANONICAL_CHAPTERS[8][0] == "18:02"
    assert sources_tool.CANONICAL_CHAPTERS[13][0] == "27:07"
    for ts, label in sources_tool.CANONICAL_CHAPTERS:
        words = label.split()
        assert 1 <= len(words) <= 4, f"Chapter {ts} label too long ({len(words)} words): {label}"
        assert f"`{ts}` {label}" in meta_text or f"{ts} {label}" in meta_text

    # No leaked internal code tokens in dist/metadata_seo.md
    for leaked in (
        "thumbnail_gen.py",
        "manim_3d",
        "dist/thumbnails/manifest.json",
        "has_channel_logo",
        "question_count",
        "ThreeDScene",
        "institutional_plaque_3d",
        "radial_gauge_3d",
        "bar_chart_3d",
        "variant_a",
        "variant_b",
        "variant_c",
    ):
        assert leaked not in meta_text, f"Leaked internal code token {leaked!r} in dist/metadata_seo.md"

    # Always كوكل (never غوغل) in Arabic prose
    for path in (
        REPO_ROOT / "videos" / "iraq-digital-govt" / "metadata_seo.md",
        REPO_ROOT / "videos" / "iraq-digital-govt" / "engagement_kit.md",
        REPO_ROOT / "videos" / "iraq-digital-govt" / "captions.ar.srt",
        REPO_ROOT / "plan" / "مصادر.md",
    ):
        txt = path.read_text(encoding="utf-8")
        assert "غوغل" not in txt, f"Found forbidden spelling 'غوغل' in {path.name}"

    # Verified April 2025 Ur Portal figure in engagement_kit.md (not stale 'أكثر من 600 خدمة')
    assert "أكثر من 600 خدمة" not in kit_text
    assert "1,048" in kit_text
    assert "591" in kit_text
    assert "457" in kit_text


def test_zero_tracking_query_params_in_dist_and_plan_sources():
    tracking_keys = set(sources_tool.TRACKING_QUERY_KEYS)
    url_re = re.compile(r"https?://[^\s\)\]>\"']+")
    files_to_check = [
        REPO_ROOT / "videos" / "iraq-digital-govt" / "metadata_seo.md",
        REPO_ROOT / "videos" / "iraq-digital-govt" / "engagement_kit.md",
        REPO_ROOT / "plan" / "sources.json",
        REPO_ROOT / "plan" / "مصادر.md",
    ]
    for path in files_to_check:
        text = path.read_text(encoding="utf-8")
        for raw_url in url_re.findall(text):
            parsed = urlparse(raw_url.rstrip(".,;:"))
            qkeys = {k.lower() for k in parse_qs(parsed.query, keep_blank_values=True)}
            bad = sorted(k for k in qkeys if k in tracking_keys or k.startswith("utm_"))
            assert not bad, f"Tracking params {bad} found in {path.name}: {raw_url}"


def test_bilingual_captions_date_alignment_and_wcag_sfx_cues():
    ar_srt = (REPO_ROOT / "videos" / "iraq-digital-govt" / "captions.ar.srt").read_text(encoding="utf-8")
    en_srt = (REPO_ROOT / "videos" / "iraq-digital-govt" / "captions.en.srt").read_text(encoding="utf-8")

    # Bilingual Cue #1 date drift fixed (no spurious November 4, 2026)
    assert "November 4, 2026" not in en_srt

    # WCAG 2.2 SC 1.2.2 non-speech SFX/music cue annotations present in both AR and EN
    ar_sfx = re.findall(r"\[[^\]]+\]", ar_srt)
    en_sfx = re.findall(r"\[SFX:[^\]]+\]", en_srt)
    assert len(ar_sfx) >= 5, f"Expected >= 5 Arabic non-speech cues, found {len(ar_sfx)}"
    assert len(en_sfx) >= 5, f"Expected >= 5 English [SFX: ...] cues, found {len(en_sfx)}"


# ---------------------------------------------------------------------------
# 3. media_selector.py: parallel offline validation, DNS cache, strict preflight, multi-domain
# ---------------------------------------------------------------------------


def test_resolve_all_assets_offline_uses_bounded_thread_pool(tmp_path, monkeypatch):
    discovered = {f"asset_{i:02d}.jpg": [f"shot{i:02d}"] for i in range(1, 9)}
    monkeypatch.setattr(media_selector, "discover_referenced_assets", lambda: discovered)
    monkeypatch.setattr(media_selector, "load_allowed_domains", lambda: set())
    monkeypatch.setattr(media_selector, "_load_manifest_index", lambda: {})
    monkeypatch.setattr(media_selector, "_attach_file_hash_metadata", lambda meta, rel: meta)

    pool_max_workers: list[int] = []
    real_tpe = concurrent.futures.ThreadPoolExecutor

    class _SpyExecutor(real_tpe):
        def __init__(self, max_workers=None, *args, **kwargs):
            pool_max_workers.append(max_workers)
            super().__init__(max_workers=max_workers, *args, **kwargs)

    monkeypatch.setattr(media_selector.concurrent.futures, "ThreadPoolExecutor", _SpyExecutor)

    def _fake_ensure_asset(rel_path, fetch_remote=True, **kwargs):
        assert fetch_remote is False
        time.sleep(0.025)
        return {
            "path": rel_path,
            "source_type": "procedural-cinematic",
            "width": 3840,
            "height": 2160,
        }

    monkeypatch.setattr(media_selector, "ensure_asset", _fake_ensure_asset)

    t0 = time.monotonic()
    records = media_selector.resolve_all_assets(fetch_remote=False, write_manifest=False)
    elapsed = time.monotonic() - t0

    assert len(records) == 8
    assert [r["path"] for r in records] == list(discovered.keys())
    assert pool_max_workers == [media_selector.DEFAULT_RESOLVE_WORKERS]
    # 8 * 0.025s = 0.20s sequentially; parallel with 6 workers completes well under 0.14s
    assert elapsed < 0.15, f"Offline resolve_all_assets did not run in parallel ({elapsed:.3f}s)"


def test_dns_cache_reuses_public_lookup_expires_ttl_and_blocks_ssrf(monkeypatch):
    media_selector.clear_dns_cache()
    allowed = {"upload.wikimedia.org", "commons.wikimedia.org"}
    calls = {"count": 0}

    def _public_getaddrinfo(host, port, family=0, type=0, proto=0, flags=0):
        calls["count"] += 1
        return [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("91.198.174.192", port))]

    monkeypatch.setattr(socket, "getaddrinfo", _public_getaddrinfo)
    url = "https://upload.wikimedia.org/wikipedia/commons/a/a9/Example.jpg"

    _u1, ips1, _infos1 = media_selector.resolve_and_validate_remote_url(url, allowed_domains=allowed)
    _u2, ips2, _infos2 = media_selector.resolve_and_validate_remote_url(url, allowed_domains=allowed)
    assert ips1 == ["91.198.174.192"]
    assert ips2 == ["91.198.174.192"]
    assert calls["count"] == 1, "Second lookup should hit the DNS cache"

    # Simulate TTL expiry -> forces fresh lookup
    monkeypatch.setattr(media_selector, "DNS_CACHE_TTL_SECONDS", 0.01)
    media_selector.clear_dns_cache()
    media_selector.resolve_and_validate_remote_url(url, allowed_domains=allowed)
    time.sleep(0.02)
    media_selector.resolve_and_validate_remote_url(url, allowed_domains=allowed)
    assert calls["count"] == 3, "Expired TTL entry must trigger a fresh DNS lookup"

    # SSRF private IP must be rejected and NEVER cached
    ssrf_calls = {"count": 0}

    def _private_getaddrinfo(host, port, family=0, type=0, proto=0, flags=0):
        ssrf_calls["count"] += 1
        return [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("10.0.0.5", port))]

    monkeypatch.setattr(media_selector, "DNS_CACHE_TTL_SECONDS", 300.0)
    monkeypatch.setattr(socket, "getaddrinfo", _private_getaddrinfo)
    with pytest.raises(ValueError, match="SSRF blocked"):
        media_selector.resolve_and_validate_remote_url(url, allowed_domains=allowed)
    with pytest.raises(ValueError, match="SSRF blocked"):
        media_selector.resolve_and_validate_remote_url(url, allowed_domains=allowed)
    assert ssrf_calls["count"] == 2, "Blocked SSRF IP must never be cached"
    media_selector.clear_dns_cache()


def test_preflight_cli_fails_explicitly_on_missing_disk_files_and_passes_when_ready(tmp_path):
    real_dir = tmp_path / "real"
    real_dir.mkdir()
    manifest = tmp_path / "media_manifest.json"
    manifest.write_text(
        json.dumps(
            [
                {
                    "path": "baghdad_skyline.jpg",
                    "source_type": "real_photo",
                    "source_category": "real_photo",
                    "width": 3840,
                    "height": 2160,
                }
            ]
        ),
        encoding="utf-8",
    )

    # Missing file on disk -> MUST exit non-zero (no false green)
    proc_fail = subprocess.run(
        [
            sys.executable,
            str(REPO_ROOT / "pipeline" / "media_selector.py"),
            "--preflight",
            "--manifest",
            str(manifest),
            "--real-dir",
            str(real_dir),
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc_fail.returncode != 0
    report_fail = json.loads(proc_fail.stdout)
    assert report_fail["missing_files"] == ["baghdad_skyline.jpg"]
    assert report_fail["ready_for_real_4k"] is False

    # Create real photo file on disk -> MUST exit 0
    (real_dir / "baghdad_skyline.jpg").write_bytes(b"\xff\xd8\xff\xe0" + b"0" * 128)
    proc_ok = subprocess.run(
        [
            sys.executable,
            str(REPO_ROOT / "pipeline" / "media_selector.py"),
            "--preflight",
            "--manifest",
            str(manifest),
            "--real-dir",
            str(real_dir),
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc_ok.returncode == 0
    report_ok = json.loads(proc_ok.stdout)
    assert report_ok["missing_files"] == []
    assert report_ok["ready_for_real_4k"] is True


def test_multidomain_4k_sourcing_supports_pixabay_when_configured(monkeypatch):
    allowed = {
        "commons.wikimedia.org",
        "upload.wikimedia.org",
        "api.openverse.org",
        "www.loc.gov",
        "pixabay.com",
        "cdn.pixabay.com",
    }
    monkeypatch.setenv("PIXABAY_API_KEY", "test-key-123")
    monkeypatch.setattr(media_selector, "fetch_wikimedia_candidates", lambda q, a, timeout=8: [])
    monkeypatch.setattr(media_selector, "fetch_openverse_candidates", lambda q, a, timeout=8: [])
    monkeypatch.setattr(media_selector, "fetch_loc_candidates", lambda q, a, timeout=8: [])

    def _fake_safe_get(url, allowed_domains, params=None, headers=None, timeout=8):
        assert url == "https://pixabay.com/api/"
        return SimpleNamespace(
            status_code=200,
            json=lambda: {
                "hits": [
                    {
                        "id": 991,
                        "imageURL": "https://cdn.pixabay.com/photo/2024/01/01/baghdad_bridge_4k.jpg",
                        "imageWidth": 4096,
                        "imageHeight": 2160,
                        "tags": "baghdad bridge tigris river cityscape architecture",
                        "user": "IraqPhotographer",
                    },
                    {
                        "id": 992,
                        "imageURL": "https://untrusted-stock.example.com/blocked.jpg",
                        "imageWidth": 4096,
                        "imageHeight": 2160,
                        "tags": "baghdad bridge tigris river",
                        "user": "BlockedDomain",
                    },
                ]
            },
        )

    monkeypatch.setattr(media_selector, "_safe_http_get", _fake_safe_get)

    ranked = media_selector.fetch_multidomain_4k_candidates(
        "Baghdad bridge Tigris river cityscape",
        allowed_domains=allowed,
    )
    assert len(ranked) == 1
    assert ranked[0]["source_domain"] == "cdn.pixabay.com"
    assert ranked[0]["is_4k"] is True
    assert ranked[0]["license"] == "Pixabay License"
