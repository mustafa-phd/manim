"""Consolidated Domain Suite: QC Gates, Flash Screener, SVG Security, Performance & CI Hygiene."""

from __future__ import annotations

import ast
import hashlib
import io
import json
import os
import re
import shutil
import struct
import subprocess
import sys
import types
from pathlib import Path
from types import SimpleNamespace

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from conftest import FakeMobject, make_manifest_entry  # noqa: E402
from components import icons  # noqa: E402
from pipeline import brand_assets, episode, media_selector, qc_core, qc_delivery, qc_local, qc_visual  # noqa: E402


@pytest.fixture
def make_fake_mobject():
    """Return a factory creating headless FakeMobject geometry stubs."""
    return lambda **kwargs: FakeMobject(**kwargs)


# ---------------------------------------------------------------------------
# 1. SVG Sanitization & Security
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "malicious_svg",
    [
        '<!DOCTYPE svg [<!ENTITY xxe SYSTEM "file:///etc/passwd">]><svg xmlns="http://www.w3.org/2000/svg"/>',
        '<!ENTITY foo "bar"><svg xmlns="http://www.w3.org/2000/svg"/>',
        '<?xml-stylesheet type="text/xsl" href="evil.xsl"?><svg xmlns="http://www.w3.org/2000/svg"/>',
        "",
        "<html><body><script>alert(1)</script></body></html>",
        '<svg xmlns="http://www.w3.org/2000/svg"><g><rect width="10"/></svg>',
    ],
)
def test_svg_sanitizer_rejects_dtd_entities_and_malformed_xml(malicious_svg: str):
    with pytest.raises(ValueError):
        icons.sanitize_svg_markup(malicious_svg)


def test_svg_sanitizer_strips_scripts_event_handlers_and_external_css(repo_ast_cache):
    dirty = (
        '<svg xmlns="http://www.w3.org/2000/svg" xmlns:xhtml="http://www.w3.org/1999/xhtml" '
        'xml:base="https://evil.test/" onload="alert(1)"><script>evil()</script><xhtml:script>evilNs()</xhtml:script>'
        '<style>@import url("https://evil.test/x.css"); '
        'rect { background-image: image-set("https://evil.test/a.png" 1x, url("https://evil.test/b.png") 2x); '
        'mask-image: -webkit-image-set("https://evil.test/c.png" 1x); '
        'list-style-image: \\69 mage-set("https://evil.test/d.png" 1x); fill: red; }</style>'
        '<a href="https://evil.test/phish"><rect width="10" height="10" onclick="steal()" '
        'style="background: image-set(\'https://evil.test/inline.png\' 1x)" fill="#fff"/></a></svg>'
    )
    lower = icons.sanitize_svg_markup(dirty).lower()
    assert all(
        tok not in lower
        for tok in ("<script", "evilns", "xml:base", "base=", "onload", "onclick", "evil.test", "@import", "image-set")
    )
    assert "<rect" in lower
    from components import arabic
    from pipeline import common

    icons_tree = repo_ast_cache.get_tree(REPO_ROOT / "components" / "icons.py")
    assert any(
        isinstance(n, ast.Call)
        and any(
            kw.arg == "java_script_enabled" and isinstance(kw.value, ast.Constant) and kw.value.value is False
            for kw in n.keywords
        )
        and any(
            kw.arg == "offline" and isinstance(kw.value, ast.Constant) and kw.value.value is True for kw in n.keywords
        )
        for n in ast.walk(icons_tree)
    )
    assert (
        icons._CHROMIUM_NETWORK_ISOLATION_ARGS
        == icons.CHROMIUM_SVG_ISOLATION_ARGS
        == common.CHROMIUM_SVG_ISOLATION_ARGS
    )
    assert {"--disable-javascript", "--proxy-server=http://127.0.0.1:0", "--proxy-bypass-list=<-loopback>"}.issubset(
        common.CHROMIUM_SVG_ISOLATION_ARGS
    )
    host_rules = [a for a in common.CHROMIUM_SVG_ISOLATION_ARGS if a.startswith("--host-resolver-rules=")]
    assert len(host_rules) == 1 and "MAP * ~NOTFOUND" in host_rules[0] and "MAP localhost ~NOTFOUND" in host_rules[0]
    assert "abort" in repo_ast_cache.call_names(icons_tree)
    assert any(
        isinstance(n, ast.List)
        and any(isinstance(el, ast.Constant) and el.value == "--" for el in n.elts)
        and any(isinstance(sub, ast.Name) and sub.id == "tmp_svg_path" for sub in ast.walk(n))
        for n in ast.walk(icons_tree)
    )
    src_tool_tree = repo_ast_cache.get_tree(REPO_ROOT / "pipeline" / "sources_tool.py")
    assert "Draft7Validator" in repo_ast_cache.call_names(src_tool_tree) and not any(
        isinstance(n, ast.Import) and any(a.name == "subprocess" for a in n.names) for n in ast.walk(src_tool_tree)
    )
    with pytest.raises(ValueError, match="weight"):
        arabic.resolve_kufi_font_path("../etc/passwd")
    arabic.resolve_kufi_font_path.cache_clear()
    orig_home = Path.home
    try:
        for exc_cls in (RuntimeError, KeyError):
            def _boom_home(_c=exc_cls):
                raise _c("no home")

            Path.home = staticmethod(_boom_home)  # type: ignore[assignment]
            assert len(arabic._portable_font_dirs()) >= 1
    finally:
        Path.home = orig_home  # type: ignore[assignment]
        arabic.resolve_kufi_font_path.cache_clear()


@pytest.mark.requires_manim
def test_bundled_brand_logo_and_sample_icon_sanitize_cleanly(repo_ast_cache):
    logo = REPO_ROOT / "assets" / "brand" / "logo_nobg.svg"
    assert logo.is_file()
    cleaned = icons.sanitize_svg_markup(repo_ast_cache.get_text(logo))
    assert "<svg" in cleaned.lower()
    assert callable(icons._rasterize_svg_to_png)
    with pytest.raises(ValueError):
        icons._strip_svg_gradients('<!DOCTYPE svg><svg xmlns="http://www.w3.org/2000/svg"/>')


# ---------------------------------------------------------------------------
# 2. Flash Screener (WCAG 2.2 SC 2.3.1), Deduplication & Seam Guard
# ---------------------------------------------------------------------------


@pytest.mark.requires_numpy
def test_flash_screener_60fps_strobes_seam_and_deduplication():
    assert qc_local.analyze_rgb_frames is qc_core.analyze_rgb_frames
    assert qc_local.flash_screen is qc_core.flash_screen
    assert qc_local.resolve_flash_sample_fps() >= 60
    w, h = 16, 16
    black = bytes([0, 0, 0] * (w * h))
    white = bytes([255, 255, 255] * (w * h))
    # 10 Hz strobe at 60fps must fail
    strobe = [white if (i // 3) % 2 == 0 else black for i in range(60)]
    res = qc_core.analyze_rgb_frames(strobe, sample_fps=60, width=w, height=h)
    assert res["pass"] is False
    # Seam-straddling flashes across 1-second boundary (frames 50..70) must fail
    seam = [black] * 48 + [white if i % 2 == 0 else black for i in range(16)] + [black] * 56
    seam_res = qc_core.analyze_rgb_frames(seam, sample_fps=60, width=w, height=h)
    assert seam_res["pass"] is False


def test_failed_flash_decode_never_silently_passes(monkeypatch: pytest.MonkeyPatch, tmp_path: Path):
    dummy_mp4 = tmp_path / "broken.mp4"
    dummy_mp4.write_bytes(b"not a video")

    def _boom(*_a, **_kw):
        raise RuntimeError("ffmpeg decode failed")

    monkeypatch.setattr(qc_core, "stream_rgb24_frames", _boom)
    with pytest.raises(RuntimeError, match="ffmpeg decode failed"):
        qc_core.flash_screen(dummy_mp4)


# ---------------------------------------------------------------------------
# 3. QC Local Audits: Clips, Live Delivery, Visual QC, FFmpeg Escaping & CI
# ---------------------------------------------------------------------------


@pytest.mark.requires_pil
def test_qc_local_clips_and_live_delivery_audits_pass(live_clips_audit, live_delivery_audit):
    clips_res = live_clips_audit
    assert clips_res["ok"] is True
    assert clips_res["checked_count"] == 138
    assert clips_res["flat_background_files"] == []
    live_res = live_delivery_audit
    assert live_res["ok"] is True, f"Live delivery audit failed: {live_res}"


@pytest.mark.requires_pil
def test_audit_clips_directory_rejects_flat_fallback_background(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    from PIL import Image as pil_image
    import builtins
    import random
    from pipeline.common import inject_png_cicp

    ep_dir = tmp_path / "videos" / "demo"
    (ep_dir / "clips").mkdir(parents=True)
    clip_path = ep_dir / "clips" / "ch01_S01Demo.png"
    real_import = builtins.__import__
    no_numpy = lambda name, *a, **kw: (
        (_ for _ in ()).throw(ImportError("no numpy"))
        if name == "numpy" or name.startswith("numpy.")
        else real_import(name, *a, **kw)
    )
    pil_image.new("RGB", (1280, 720), (18, 0, 43)).save(clip_path)
    for disable_np in (False, True):
        if disable_np:
            monkeypatch.setattr(builtins, "__import__", no_numpy)
        res = qc_local.audit_clips_directory(episode_dir=ep_dir, repo_root=tmp_path)
        assert res["ok"] is False and [f["file"] for f in res["flat_background_files"]] == ["ch01_S01Demo.png"]
    monkeypatch.undo()
    rng = random.Random(42)
    row = bytes(
        c
        for _ in range(1280)
        for c in (
            max(0, min(255, 22 + rng.randint(-6, 6))),
            max(0, min(255, 8 + rng.randint(-6, 6))),
            max(0, min(255, 44 + rng.randint(-6, 6))),
        )
    )
    pil_image.frombytes("RGB", (1280, 720), row * 720).save(clip_path)
    inject_png_cicp(clip_path)
    for disable_np in (False, True):
        if disable_np:
            monkeypatch.setattr(builtins, "__import__", no_numpy)
        res = qc_local.audit_clips_directory(episode_dir=ep_dir, repo_root=tmp_path)
        assert res["ok"] is True and res["flat_background_files"] == []


def _run_manifest_check(tmp_path: Path, entries: list[dict]) -> dict:
    mpath = tmp_path / "assets" / "media_manifest.json"
    mpath.parent.mkdir(parents=True, exist_ok=True)
    mpath.write_text(json.dumps(entries, ensure_ascii=False), encoding="utf-8")
    return qc_local.check_media_manifest_native_resolution(manifest_path=mpath, repo_root=tmp_path)


@pytest.mark.parametrize(
    ("entries", "expected_ok", "expected_tok"),
    [
        (
            [
                make_manifest_entry(),
                make_manifest_entry(
                    path="baghdad_8k.jpg",
                    source_url="https://upload.wikimedia.org/wikipedia/commons/c/cd/Baghdad_8k.jpg",
                ),
            ],
            True,
            None,
        ),
        ([make_manifest_entry(source_width=10000, source_height=6667)], True, None),
        ([make_manifest_entry(source_width=3840, source_height=2160, is_4k=True, is_8k=True)], False, "is_8k"),
        ([make_manifest_entry(is_4k=False, is_8k=True)], False, "contradictory"),
        ([make_manifest_entry(source_width=1920, source_height=1080, is_4k=False, is_8k=False)], False, "3840x2160"),
        ([make_manifest_entry(source_width=12000, source_height=11000)], False, "MAX_IMAGE_PIXELS"),
        ([make_manifest_entry(size_bytes=media_selector.MAX_IMAGE_BYTES + 1)], False, "MAX_IMAGE_BYTES"),
        ([make_manifest_entry(attribution="Porcelanosa showroom interior")], False, "porcelanosa"),
        ([make_manifest_entry(query="soldier marching in parade")], False, "denylist"),
        (
            [
                make_manifest_entry(
                    source_url="https://upload.wikimedia.org/wikipedia/commons/thumb/a/ab/X.jpg/800px-X.jpg"
                )
            ],
            False,
            "/thumb/",
        ),
        ([make_manifest_entry(path="a.jpg"), make_manifest_entry(path="b.jpg")], False, "duplicate source_url"),
        ([make_manifest_entry(context_ar="خدمات \u063a\u0648\u063a\u0644 السحابية")], False, "forbidden Arabic"),
    ],
)
def test_media_manifest_validation_rules(tmp_path: Path, entries, expected_ok, expected_tok):
    """Parametrized resolution, pixel/byte cap, denylist, duplicate URL, and Arabic text checks on media_manifest."""
    res = _run_manifest_check(tmp_path, entries)
    assert_audit_violations(res, (expected_tok,) if expected_tok else (), ok=expected_ok)


def test_media_manifest_disk_size_and_portrait_registry(tmp_path: Path, write_files):
    """Verify on-disk byte cap and episode PORTRAIT_REGISTRY existence enforcement."""
    big_file = tmp_path / "assets" / "real" / "oversized.jpg"
    big_file.parent.mkdir(parents=True, exist_ok=True)
    with big_file.open("wb") as fh:
        fh.truncate(media_selector.MAX_IMAGE_BYTES + 1024)
    assert_audit_violations(
        _run_manifest_check(tmp_path, [make_manifest_entry(path="oversized.jpg")]), ("on-disk size",)
    )
    big_file.unlink()
    ep_cfg_key = f"videos/{qc_local.DEFAULT_EPISODE_SLUG}/episode_config.py"
    write_files({ep_cfg_key: 'PORTRAIT_REGISTRY = {"demo": "missing_person.png"}\n'})
    assert_audit_violations(_run_manifest_check(tmp_path, [make_manifest_entry()]), ("missing_person.png",))
    write_files({"assets/people/missing_person.png": b"PNG"})
    assert _run_manifest_check(tmp_path, [make_manifest_entry()])["ok"] is True


@pytest.mark.requires_pil
def test_headless_visual_qc_catches_edge_clipping_and_caption_intrusion(tmp_path: Path):
    from PIL import Image as pil_image, ImageDraw as pil_draw

    def _eval_frame(
        name: str, bg: tuple[int, int, int], rects: list[tuple[tuple[int, int, int, int], tuple[int, int, int]]]
    ):
        p = tmp_path / name
        im = pil_image.new("RGB", (1280, 720), bg)
        draw = pil_draw.Draw(im)
        for rect, fill in rects:
            draw.rectangle(rect, fill=fill)
        im.save(p)
        return qc_local.audit_rendered_pngs([p])["results"][0]["visual_qc"]

    clean_res = _eval_frame(
        "clean.png", (18, 0, 43), [((30, 26, 138, 80), (245, 245, 255)), ((1160, 200, 1275, 500), (155, 110, 60))]
    )
    assert clean_res["ok"] is True, clean_res["violations"]
    res = _eval_frame("bright.png", (255, 255, 255), [])
    assert res["ok"] is False and all(
        any(tok in v for v in res["violations"]) for tok in ("10% SMPTE", "bottom-2%", "bottom-10%")
    )
    for side, rect in {
        "top": (400, 10, 880, 50),
        "bottom": (400, 660, 880, 695),
        "left": (10, 260, 110, 440),
        "right": (1170, 260, 1265, 440),
    }.items():
        r_side = _eval_frame(f"smpte_{side}.png", (18, 0, 43), [(rect, (248, 250, 252))])
        assert r_side["ok"] is False and any(f"on {side} side" in v for v in r_side["violations"])
    r_clip = _eval_frame("bottom_clip.png", (18, 0, 43), [((300, 706, 980, 719), (248, 250, 252))])
    assert r_clip["ok"] is False and any("bottom-2%" in v for v in r_clip["violations"])
    r_safe_low = _eval_frame("safe_above_bottom10.png", (18, 0, 43), [((320, 616, 960, 644), (248, 250, 252))])
    assert r_safe_low["ok"] is True, r_safe_low["violations"]
    r_cap = _eval_frame("caption_band.png", (18, 0, 43), [((320, 652, 960, 680), (248, 250, 252))])
    assert r_cap["ok"] is False and any("caption" in v for v in r_cap["violations"])


def _scan_chapter_ast(
    src_or_tree, rel: str = "shots99.py", *, is_chapter: bool = True, editorial_rules=None
) -> list[str]:
    """Run the production single-pass _UnifiedStaticAuditVisitor on synthetic code."""
    tree = ast.parse(src_or_tree, filename=rel) if isinstance(src_or_tree, str) else src_or_tree
    visitor = qc_visual._UnifiedStaticAuditVisitor(
        rel=rel,
        is_chapter=is_chapter,
        check_rtl=False,
        check_image_open=False,
        available_icons=None,
        editorial_rules=editorial_rules,
    )
    visitor.visit(tree)
    return list(visitor.layout_icon_violations) + list(visitor.bidi_numeral_violations)


def test_static_ast_scene_inheritance_rtl_and_bidi_numeral_gate(tmp_path: Path, live_static_ast_audit):
    # 1. Compliant production repository passes with 0 violations and 100% scene coverage
    prod = live_static_ast_audit
    assert prod["ok"] is True, prod["violations"]
    assert prod["rtl_safe_bounds_violations"] == 0
    assert prod["bidi_numeral_violations"] == 0
    assert prod["scene_inheritance_violations"] == 0
    assert prod["scene_coverage_pct"] == 100.0
    # 2. Injected violations fail with file and line numbers
    ep_ch = tmp_path / "videos" / "demo" / "chapters"
    ep_ch.mkdir(parents=True)
    (tmp_path / "components").mkdir(parents=True)
    (tmp_path / "components" / "arabic.py").write_text("def ar(t): return MarkupText(t)\n", encoding="utf-8")
    (tmp_path / "components" / "bad_comp.py").write_text("x = Text('raw')\n", encoding="utf-8")
    (ep_ch / "shots01_demo.py").write_text(
        "class S01Bad(ThreeDScene):\n"
        "    def construct(self):\n"
        "        a = MarkupText('bypass')\n"
        "        b = 'خدمات \u063a\u0648\u063a\u0644'\n"
        "        c = 'قانون \u0661\u0667 لسنة 2025'\n"
        "        d = '\u2066unbalanced'\n",
        encoding="utf-8",
    )
    bad = qc_local.audit_static_scene_and_rtl_ast(episode_dir=tmp_path / "videos" / "demo", repo_root=tmp_path)
    assert bad["ok"] is False
    assert bad["rtl_safe_bounds_violations"] == 2
    assert bad["bidi_numeral_violations"] == 3
    assert bad["scene_inheritance_violations"] == 1
    assert any("shots01_demo.py:1:" in v for v in bad["violations"])
    assert any("shots01_demo.py:4:" in v for v in bad["violations"])
    assert any("shots01_demo.py:5:" in v for v in bad["violations"])
    assert any("shots01_demo.py:6:" in v for v in bad["violations"])


def test_escape_ffmpeg_filter_path_and_8k60_checklist_parity(tmp_path: Path):
    escaped = qc_local.escape_ffmpeg_filter_path("/tmp/a:b'c.srt")
    assert "\\:" in escaped and "\\'" in escaped
    with pytest.raises(ValueError):
        qc_local.escape_ffmpeg_filter_path("bad\npath.srt")
    # 8K60 upload checklist rejects legacy 4K-only text
    bad_seo = tmp_path / "metadata_seo.md"
    bad_seo.write_text("# SEO\nUpload 4K60 master.\n", encoding="utf-8")
    res = qc_local.check_8k60_upload_checklist_parity(bad_seo)
    assert res["ok"] is False


def test_github_workflows_instant_merge_and_cache_cleanup(repo_ast_cache):
    wf_dir = REPO_ROOT / ".github" / "workflows"
    assert {p.name for p in wf_dir.iterdir() if p.is_file()} == {"instant-merge.yml", "cache-cleanup.yml"}
    assert not (wf_dir / "ci.yml").exists(), "ci.yml must be removed"
    im_yml, cc_yml = (
        repo_ast_cache.get_text(wf_dir / "instant-merge.yml"),
        repo_ast_cache.get_text(wf_dir / "cache-cleanup.yml"),
    )
    for req in (
        "concurrency:",
        "cancel-in-progress: false",
        "-pr-${{ github.event.pull_request.number || inputs.pr_number || github.run_id }}",
        "branches: [main]",
        "github.event.pull_request.base.ref == 'main'",
        "contents: write",
        "pull-requests: write",
        "actions: write",
        "update-branch",
        '"BEHIND"',
        "--squash",
        "--merge",
        "--rebase",
        "--delete-branch",
        "headRefName",
        "delete_head_branch",
        "git/refs/heads/",
        "cleanup_pr_caches",
        "actions/cache/usage",
        "1073741824",
        '"MERGED"',
        '"CLOSED"',
        "is_draft",
        '"CONFLICTING"',
    ):
        assert req in im_yml, f"Missing in instant-merge.yml: {req}"
    for forb in (
        "checks: read",
        "ci.yml",
        "wait_for_ci_checks",
        "warm_main_ci_cache",
        "dispatch_ci_after_behind_update",
        "workflow_run",
        "check-runs",
        'try_merge "--admin"',
    ):
        assert forb not in im_yml, f"Forbidden in instant-merge.yml: {forb}"
    for req in (
        "contents: write",
        "actions: write",
        "pull-requests: read",
        "types: [closed]",
        "cron: '17 3 * * *'",
        "workflow_dispatch:",
        "concurrency:",
        "cancel-in-progress: false",
        "flatten_msg()",
        "is_transient_error()",
        "run_gh_with_retry()",
        "failed_count",
        "print_cache_usage",
        "treating as clean no-op",
        "stitch/pr-assets",
        "sweep_stale_stitch_branches",
        "open_pr_head_map",
        "open_pr_lookup_ok",
        "max_branch_deletions",
    ):
        assert req in cc_yml, f"Missing in cache-cleanup.yml: {req}"
    for forb in (
        "pull-requests: write",
        "venv-Linux-py3.12-*",
        "keeps active main .venv cache",
        "active main .venv cache",
    ):
        assert forb not in cc_yml, f"Forbidden in cache-cleanup.yml: {forb}"
    for wf_path in sorted(wf_dir.glob("*.yml")):
        assert not re.search(r"cron:\s*['\"]?0\s+", repo_ast_cache.get_text(wf_path)), (
            f":00 cron forbidden in {wf_path.name}"
        )
    for wf_name, wf_text in (("instant-merge.yml", im_yml), ("cache-cleanup.yml", cc_yml)):
        blocks = []
        for part in wf_text.split("run: |\n")[1:]:
            script_lines = []
            for line in part.splitlines():
                if line.startswith("          ") or not line.strip():
                    script_lines.append(line[10:] if line.startswith("          ") else "")
                else:
                    break
            blocks.append(script_lines)
        assert blocks, f"No run: | bash blocks found in {wf_name}"
        for idx, script_lines in enumerate(blocks):
            bash_check = subprocess.run(
                ["bash", "-n"], input="\n".join(script_lines) + "\n", capture_output=True, text=True, timeout=15
            )
            assert bash_check.returncode == 0, f"{wf_name} block #{idx}: {bash_check.stderr}"
            if wf_name == "cache-cleanup.yml":
                for line in script_lines:
                    if "gh api" in line and not line.lstrip().startswith("#"):
                        assert "run_gh_with_retry gh api" in line, f"Unretried gh api call: {line}"


def test_headless_pytest_collection_without_optional_deps():
    code = (
        "import sys, pytest\n"
        "for m in ('manim', 'PIL', 'numpy'):\n"
        "    sys.modules[m] = None\n"
        "sys.exit(pytest.main(['tests/test_suite_qc_perf_security.py', '--collect-only', '-q']))\n"
    )
    res = subprocess.run([sys.executable, "-c", code], cwd=str(REPO_ROOT), capture_output=True, text=True, timeout=30)
    assert res.returncode == 0, res.stderr


def test_qc_core_has_no_circular_import_and_weights_cover_clips(repo_ast_cache):
    """Verify qc_core has zero circular import from qc_local and QUALITY_WEIGHTS sum to 100."""
    tree = repo_ast_cache.get_tree(REPO_ROOT / "pipeline" / "qc_core.py")
    assert not any(isinstance(n, ast.ImportFrom) and any(a.name == "qc_local" for a in n.names) for n in ast.walk(tree))
    assert not hasattr(qc_local, "EXPORT_QC_PROFILES")
    assert sum(qc_local.QUALITY_WEIGHTS.values()) == 100
    assert {"clips_and_covers", "episode_contract"} <= set(qc_local.QUALITY_WEIGHTS)
    assert "template_pytest" not in qc_local.QUALITY_WEIGHTS
    cc = qc_local.check_clips_and_covers(repo_root=REPO_ROOT, check_freshness=False)
    assert cc["ok"] is True and "138/138 1280x720" in cc["detail"] and "0/0" not in cc["detail"], cc["detail"]


@pytest.mark.requires_numpy
def test_qc_export_bitrate_floors_and_sdr_bt709_guards(make_ffprobe_payload):
    """Verify export bitrate floors, color_range, SDR BT.709 enforcement, and codec tag guards."""
    assert qc_core.EXPORT_PROFILES_QC["youtube-8k60"]["min_bitrate_mbps"] == 2.0
    assert qc_core.EXPORT_PROFILES_QC["facebook-1080p60"]["min_bitrate_mbps"] == 0.5
    low_yt = qc_local.evaluate_export_media(
        make_ffprobe_payload(7680, 4320, 186, 1_500_000, hevc=True), profile="youtube-8k60"
    )
    assert low_yt["ok"] is False and any("video_bitrate_bounds" in v for v in low_yt["violations"])
    low_fb = qc_local.evaluate_export_media(
        make_ffprobe_payload(1920, 1080, 42, 300_000, hevc=False), profile="facebook-1080p60"
    )
    assert low_fb["ok"] is False and any("video_bitrate_bounds" in v for v in low_fb["violations"])
    bad_range = qc_local.evaluate_export_media(
        make_ffprobe_payload(7680, 4320, 186, 80_000_000, hevc=True, color_range="pc"), profile="youtube"
    )
    assert bad_range["ok"] is False and any("color_range" in v for v in bad_range["violations"])
    hdr_on_yt = qc_local.evaluate_export_media(
        make_ffprobe_payload(
            7680,
            4320,
            186,
            25_000_000,
            hevc=True,
            pix_fmt="yuv420p10le",
            profile="Main 10",
            color_space="bt2020nc",
            color_primaries="bt2020",
            color_transfer="smpte2084",
        ),
        profile="youtube",
    )
    assert (
        hdr_on_yt["ok"] is False
        and hdr_on_yt["checks"]["pix_fmt"]["ok"] is False
        and hdr_on_yt["checks"]["color_bt709"]["ok"] is False
    )
    hdr_on_fb = qc_local.evaluate_export_media(
        make_ffprobe_payload(
            1920,
            1080,
            42,
            4_000_000,
            hevc=False,
            color_space="bt2020nc",
            color_primaries="bt2020",
            color_transfer="smpte2084",
        ),
        profile="facebook",
    )
    assert hdr_on_fb["ok"] is False and hdr_on_fb["checks"]["color_bt709"]["ok"] is False
    ok_yt = qc_local.evaluate_export_media(
        make_ffprobe_payload(7680, 4320, 186, 25_000_000, hevc=True), profile="youtube"
    )
    assert ok_yt["ok"] is True and ok_yt["checks"]["color_bt709"]["ok"] is True, ok_yt["violations"]
    no_tag_probe = make_ffprobe_payload(7680, 4320, 186, 25_000_000, hevc=True)
    no_tag_probe["streams"][0].pop("codec_tag_string", None)
    missing_tag = qc_local.evaluate_export_media(no_tag_probe, profile="youtube")
    assert missing_tag["ok"] is False and missing_tag["checks"]["video_codec_tag"]["ok"] is False
    ok_fb = qc_local.evaluate_export_media(
        make_ffprobe_payload(1920, 1080, 42, 4_000_000, hevc=False), profile="facebook"
    )
    assert ok_fb["ok"] is True and ok_fb["checks"]["color_bt709"]["ok"] is True, ok_fb["violations"]


def test_subprocess_timeouts_and_canonical_pipeline_dedup(repo_ast_cache):
    from collections import defaultdict
    from pipeline import (
        align,
        audio_master,
        build_video,
        captions,
        common,
        episode,
        localization_and_publish,
        qc_core,
        thumbnail_gen,
    )

    pipeline_files, component_files, video_files = (
        sorted((REPO_ROOT / "pipeline").glob("*.py")),
        sorted((REPO_ROOT / "components").glob("*.py")),
        sorted((REPO_ROOT / "videos").rglob("*.py")),
    )
    checked_files = pipeline_files + [REPO_ROOT / "components" / "plates.py", REPO_ROOT / "components" / "realmedia.py"]
    missing_timeout: list[str] = []
    top_level_defs: dict[str, list[str]] = defaultdict(list)
    for path in pipeline_files + component_files + video_files:
        rel = path.relative_to(REPO_ROOT).as_posix()
        for node in repo_ast_cache.get_tree(path).body:
            if isinstance(node, ast.FunctionDef) and node.name not in ("main", "__getattr__", "__dir__"):
                top_level_defs[node.name].append(rel)
    for path in checked_files:
        rel = path.relative_to(REPO_ROOT).as_posix()
        for node in ast.walk(repo_ast_cache.get_tree(path)):
            if (
                isinstance(node, ast.Call)
                and isinstance(node.func, ast.Attribute)
                and isinstance(node.func.value, ast.Name)
                and node.func.value.id == "subprocess"
                and node.func.attr in ("run", "check_output", "check_call", "call")
            ):
                t_val = {k.arg: k.value for k in node.keywords if k.arg is not None}.get("timeout")
                if t_val is None or (isinstance(t_val, ast.Constant) and t_val.value is None):
                    missing_timeout.append(f"{rel}:{node.lineno} subprocess.{node.func.attr}")
    assert not missing_timeout, f"Unbounded subprocess calls without timeout=: {missing_timeout}"
    layer0_tok = {"pipeline/common.py", "components/tokens.py"}
    layer0_ico = {"pipeline/common.py", "components/icons.py"}
    layer0_component_migration = {
        **{
            fn: layer0_tok
            for fn in (
                "is_offline_mode",
                "require_online",
                "enforce_pillow_pixel_cap",
                "_precheck_png_pixel_cap",
                "safe_open_image",
                "_atomic_write_text",
                "_atomic_write_bytes",
            )
        },
        **{fn: layer0_ico for fn in ("_svg_sanitization_regexes", "validate_and_sanitize_svg_strict")},
    }
    dups = {
        fn: files
        for fn, files in top_level_defs.items()
        if len(files) > 1 and set(files) != layer0_component_migration.get(fn)
    }
    assert not dups, f"Duplicate top-level functions across pipeline/, components/ & videos/: {dups}"
    assert not (REPO_ROOT / "pipeline" / "finalize.py").exists()
    assert qc_core.run is common.run and qc_core.probe is common.probe and captions.load_words is align.load_words
    assert (
        callable(audio_master.build_export_profile_cmd)
        and callable(audio_master.build_encode_cmd)
        and callable(audio_master.build_mix_cmd)
    )
    assert (
        build_video.resolve_episode_clips_dir is episode.resolve_episode_clips_dir
        and audio_master.resolve_episode_dist_dir is episode.resolve_episode_dist_dir
    )
    assert localization_and_publish.load_episode_config is episode.load_episode_config
    assert (
        build_video.atomic_write_text is common.atomic_write_text
        and thumbnail_gen._atomic_write_text is common.atomic_write_text
    )


@pytest.mark.requires_manim
def test_smpte_clamp_safe_and_overflow_rejection():
    from manim import DOWN, RIGHT, Group, Rectangle
    from components.arabic import ar_paragraph, ar_title
    from components.cards import RTLGrid, build_card_shell
    from components.layout import SAFE_Y, SAFE_Y_BOTTOM, LayoutOverflowError, clamp_safe
    from components.tokens import C, MIN_FONT_SIZE

    assert SAFE_Y_BOTTOM == -3.20
    assert qc_local.VISUAL_QC_BOTTOM_CAPTION_FRAC == 0.10
    low_box = Rectangle(width=2.0, height=1.0).move_to([0.0, -3.5, 0.0])
    clamp_safe(low_box)
    assert low_box.get_bottom()[1] >= SAFE_Y_BOTTOM - 1e-3
    assert low_box.get_top()[1] <= SAFE_Y + 1e-3
    wide_cards = Group(
        Group(
            build_card_shell(6.2, 1.6, 0.22, C.SURFACE_CARD, 0.90, C.GOLD),
            ar_title("عنوان أول", size=MIN_FONT_SIZE, max_width=5.4),
        ),
        Group(
            build_card_shell(6.2, 1.6, 0.22, C.SURFACE_CARD, 0.90, C.GOLD),
            ar_title("عنوان ثاني", size=MIN_FONT_SIZE, max_width=5.4),
        ),
    ).arrange(RIGHT, buff=0.5)
    with pytest.raises(LayoutOverflowError):
        clamp_safe(wide_cards)
    with pytest.raises(LayoutOverflowError):
        RTLGrid().place_in_body(wide_cards.copy())
    tall_stack = Group(
        Group(
            build_card_shell(5.4, 3.8, 0.22, C.SURFACE_CARD, 0.90, C.GOLD),
            ar_paragraph(
                "سطر أول من المحتوى\nسطر ثاني من المحتوى\nسطر ثالث من المحتوى", max_width=4.6, size=MIN_FONT_SIZE
            ),
        ),
        Group(
            build_card_shell(5.4, 3.8, 0.22, C.SURFACE_CARD, 0.90, C.GOLD),
            ar_paragraph(
                "سطر رابع من المحتوى\nسطر خامس من المحتوى\nسطر سادس من المحتوى", max_width=4.6, size=MIN_FONT_SIZE
            ),
        ),
    ).arrange(DOWN, buff=0.4)
    with pytest.raises(LayoutOverflowError):
        clamp_safe(tall_stack)


@pytest.mark.requires_manim
def test_rtl_grid_row_equalization_and_shot_scene_strict_lint(make_panel_box):
    from manim import Rectangle, ThreeDScene
    from components.cards import RTLGrid
    from components.sync import LayoutLintError, ShotScene, SyncedChapterScene

    grid = RTLGrid()
    short_c = make_panel_box(4.6, 1.6)
    tall_c = make_panel_box(4.6, 2.8)
    grid.split(short_c, tall_c)
    assert abs(float(short_c.shell.bg.height) - float(tall_c.shell.bg.height)) < 1e-2
    assert SyncedChapterScene.strict_lint is True
    assert issubclass(ShotScene, ThreeDScene)
    assert ShotScene.lint_enabled is True and ShotScene.strict_lint is True
    bad_shot = ShotScene()
    bad_shot.add(Rectangle(width=1.0, height=1.0).move_to([6.4, 0.0, 0.0]))
    with pytest.raises(LayoutLintError):
        bad_shot.tear_down()


def test_portrait_loader_symlink_guard_and_4k_admission_floor(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    """Portrait loader rejects symlink escape; media_selector enforces 4K floor and no procedural fallback."""
    from components import realmedia

    outside_cfg = tmp_path / "evil_config.py"
    outside_cfg.write_text('PORTRAIT_REGISTRY = {"pwn": "x.png"}\n', encoding="utf-8")
    ep_dir = tmp_path / "videos" / "demo-ep"
    ep_dir.mkdir(parents=True)
    (ep_dir / "episode_config.py").symlink_to(outside_cfg)
    with pytest.raises(ValueError, match="(?i)escapes|symlink"):
        realmedia.load_portrait_registry("demo-ep", repo_root=tmp_path)
    sym_ep = tmp_path / "videos" / "sym-ep"
    sym_ep.symlink_to(tmp_path)
    with pytest.raises(ValueError, match="escapes"):
        realmedia.load_portrait_registry("sym-ep", repo_root=tmp_path)
    assert media_selector.MIN_REMOTE_WIDTH == 3840 and media_selector.MIN_REMOTE_HEIGHT == 2160
    sub4k_eval = media_selector.score_candidate_relevance(
        "Baghdad night skyline",
        {
            "url": "https://upload.wikimedia.org/wikipedia/commons/a/ab/Baghdad.jpg",
            "title": "Baghdad night skyline",
            "width": 1920,
            "height": 1080,
        },
    )
    assert "below_min_resolution" in sub4k_eval["rejection_reasons"]
    fake_real = tmp_path / "assets" / "real"
    fake_real.mkdir(parents=True)
    monkeypatch.setattr(media_selector, "REAL_DIR", fake_real)
    captured_kwargs: dict = {}
    monkeypatch.setattr(
        media_selector,
        "resolve_aesthetic_background",
        lambda rel, dest, **kw: (
            captured_kwargs.update(kw) or {"path": rel, "width": 3840, "height": 2160, "source_type": "indigo_backdrop"}
        ),
    )
    media_selector.ensure_asset("ch01/test_plate.jpg", fetch_remote=False)
    assert captured_kwargs.get("allow_procedural_fallback") is False


def test_media_manifest_ssrf_redirects_and_containment_guards(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, write_files, write_json
):
    """SSRF/redirect guards in _fetch_live_manifest_metadata and symlink/path containment in preflight."""

    def _fake_head(url, **kwargs):
        assert kwargs.get("allow_redirects") is False
        return SimpleNamespace(
            status_code=302, headers={"Location": "http://169.254.169.254/latest/meta-data/"}, close=lambda: None
        )

    monkeypatch.setitem(
        sys.modules,
        "requests",
        SimpleNamespace(
            api=SimpleNamespace(head=object(), get=object()),
            head=_fake_head,
            get=lambda *_a, **_kw: (_ for _ in ()).throw(AssertionError("GET should not be called")),
        ),
    )
    monkeypatch.setattr(
        media_selector,
        "resolve_and_validate_remote_url",
        lambda url, allowed, resolve_dns=True, use_dns_cache=True: (
            (url, ["93.184.216.34"], [(2, 1, 6, "", ("93.184.216.34", 443))])
            if media_selector.is_url_allowed(url, allowed)
            else (_ for _ in ()).throw(ValueError(f"Blocked unsafe URL: {url}"))
        ),
    )
    live_res = media_selector._fetch_live_manifest_metadata(
        [
            {"path": "ssrf_ip.jpg", "source_url": "http://127.0.0.1/secret.jpg"},
            {"path": "ssrf_host.jpg", "source_url": "https://evil.example.com/a.jpg"},
            {"path": "ssrf_redir.jpg", "source_url": "https://images-assets.nasa.gov/image/test.jpg"},
        ],
        timeout=5,
    )
    assert not live_res["ssrf_ip.jpg"]["ok"] and not live_res["ssrf_host.jpg"]["ok"]
    assert not live_res["ssrf_redir.jpg"]["ok"] and "Blocked unsafe URL" in live_res["ssrf_redir.jpg"]["error"]
    write_files({"preflight_real/ch02_04/ok.jpg": b"\xff\xd8\xff\xd9", "outside.jpg": b"\xff\xd8\xff\xd9"})
    rdir = tmp_path / "preflight_real"
    (rdir / "escape_link.jpg").symlink_to(tmp_path / "outside.jpg")
    base_m = {
        "source_type": "remote",
        "source_category": "real_photo",
        "source_domain": "upload.wikimedia.org",
        "width": 3840,
        "height": 2160,
        "is_4k": True,
    }
    dict_manifest = write_json(
        "chapter_manifest.json",
        {
            "ch02_04/ok.jpg": {
                **base_m,
                "source_url": "https://upload.wikimedia.org/wikipedia/commons/a/a1/Ok.jpg",
                "source_width": 3840,
                "source_height": 2160,
                "is_8k": False,
                "attribution": "Wikimedia Commons (Ok.jpg)",
            },
            "../outside.jpg": {**base_m, "source_url": "https://upload.wikimedia.org/wikipedia/commons/a/a2/Trav.jpg"},
            "escape_link.jpg": {**base_m, "source_url": "https://upload.wikimedia.org/wikipedia/commons/a/a3/Sym.jpg"},
        },
    )
    monkeypatch.setattr(media_selector, "discover_referenced_assets", lambda *_a, **_kw: {"ch02_04/ok.jpg": ["S01"]})
    rep = media_selector.preflight_media_manifest(
        manifest_path=dict_manifest, real_dir=rdir, verify_live=False, check_unused=True
    )
    assert (
        rep["total_assets"] == 3
        and "ch02_04/ok.jpg" not in rep["missing_files"]
        and "ch02_04/ok.jpg" not in rep["unused_paths"]
    )
    assert {"../outside.jpg", "escape_link.jpg"} <= set(rep["path_containment_violation_paths"]) and rep[
        "metadata_valid"
    ] is False


def test_media_selector_headless_numpy_none_stub_guards(monkeypatch: pytest.MonkeyPatch):
    """Headless np=None guards in media_selector work with pure-Python RGB stubs."""
    monkeypatch.setattr(media_selector, "np", None)
    assert media_selector._detect_corner_and_edge_logos(None) == ([], 0.0)
    assert media_selector._detect_diagonal_and_tiled_watermarks(None)[0] == []
    monkeypatch.setattr(media_selector, "Image", SimpleNamespace(Resampling=SimpleNamespace(BILINEAR=2)))
    dark_stub = FakeRGBImage((18, 0, 43), size=(16, 9))
    bright_stub = FakeRGBImage((250, 250, 250), size=(16, 9))
    monkeypatch.setattr(media_selector, "_prepare_working_rgb_image", lambda img, _mw: (img, 16, 9))
    monkeypatch.setattr(media_selector, "_ocr_extract_text", lambda _crops, **_kw: (True, ""))
    np_unavail = media_selector.screen_image_for_watermarks_and_logos(dark_stub)
    assert np_unavail["passed"] is False and "numpy_unavailable" in np_unavail["flags"]
    monkeypatch.setattr(media_selector, "_ocr_extract_text", lambda _crops, **_kw: (False, ""))
    ocr_unavailable = media_selector.screen_image_for_watermarks_and_logos(dark_stub)
    assert ocr_unavailable["passed"] is False and "numpy_unavailable" in ocr_unavailable["flags"]
    assert media_selector.evaluate_aesthetic_harmony(dark_stub)["harmonious"] is True
    assert media_selector.evaluate_aesthetic_harmony(bright_stub)["harmonious"] is False
    assert media_selector._crop_has_text_energy(dark_stub) is False


@pytest.mark.requires_pil
def test_media_selector_numpy_none_pil_fallback_guards(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    """When np=None and Pillow is available, media_selector PIL fallbacks stay functional."""
    from PIL import Image

    monkeypatch.setattr(media_selector, "np", None)
    dark_im = Image.new("RGB", (320, 180), (18, 0, 43))
    bright_im = Image.new("RGB", (320, 180), (250, 250, 250))
    assert media_selector.screen_image_for_watermarks_and_logos(dark_im)["passed"] is True
    assert media_selector.evaluate_aesthetic_harmony(dark_im)["harmonious"] is True
    assert media_selector.evaluate_aesthetic_harmony(bright_im)["harmonious"] is False
    assert isinstance(media_selector._prepare_ocr_variants(dark_im), list)
    assert media_selector._crop_has_text_energy(dark_im) is False
    plate_dest = tmp_path / "np_none_plate.jpg"
    pw, ph = media_selector.generate_cinematic_plate("ch01/demo.jpg", plate_dest, width=320, height=180)
    assert (pw, ph) == (320, 180) and plate_dest.is_file()
    assert media_selector.classify_cached_asset_category(plate_dest) == ("procedural_4k_plate", 2, True)


def test_episode_plugin_path_traversal_rejection(tmp_path: Path, write_json):
    """EpisodePlugin rejects absolute paths, '..' traversal, and control chars across all path fields."""
    ep_iq = episode.load_episode_plugin("iraq-digital-govt", repo_root=REPO_ROOT)
    assert ep_iq.thumbnail is not None and ep_iq.thumbnail.font_family == "Kufam"

    def _base(slug: str) -> dict:
        return {
            "slug": slug,
            "title_ar": "اختبار أمني",
            "output_stem": "sec_ep",
            "script_filename": "script.txt",
            "chapters": [{"index": 1, "driver": "ch01_test.py", "scene": "Ch01Scene", "title_ar": "مقدمة"}],
            "media_asset_bases": {"ch01": "ch01"},
            "thumbnail": {
                "headline": "عنوان",
                "subtitle": "فرعي",
                "kicker": "تحليل",
                "emblem_path": "assets/emblem.png",
                "banner_path": "assets/banner.jpg",
            },
        }

    write_json(tmp_path / "videos" / "sec-ep" / "episode.json", _base("sec-ep"))
    assert episode.load_episode_plugin("sec-ep", repo_root=tmp_path).slug == "sec-ep"
    bad_mutations = [
        lambda d: d["thumbnail"].__setitem__("emblem_path", "/etc/passwd"),
        lambda d: d["thumbnail"].__setitem__("emblem_path", "../../secret.png"),
        lambda d: d["thumbnail"].__setitem__("banner_path", "../outside/banner.jpg"),
        lambda d: d["thumbnail"].__setitem__("banner_path", "/tmp/evil.jpg"),
        lambda d: d["chapters"][0].__setitem__("driver", "../escape.py"),
        lambda d: d["chapters"][0].__setitem__("driver", "/tmp/evil.py"),
        lambda d: d.__setitem__("script_filename", "../script.txt"),
        lambda d: d.__setitem__("output_stem", "../evil_stem"),
        lambda d: d.__setitem__("media_asset_bases", {"ch01": "/etc/shadow"}),
        lambda d: d.__setitem__("media_asset_bases", {"ch01": "../../outside"}),
        lambda d: d["thumbnail"].__setitem__("emblem_path", "assets/bad\nname.png"),
    ]
    for idx, mutate in enumerate(bad_mutations):
        ep_slug = f"sec-ep-{idx}"
        payload = _base(ep_slug)
        mutate(payload)
        write_json(tmp_path / "videos" / ep_slug / "episode.json", payload)
        with pytest.raises(ValueError):
            episode.load_episode_plugin(ep_slug, repo_root=tmp_path)


def test_manifest_provenance_and_rendered_ocr_qc(tmp_path: Path, write_files, write_json):
    """Manifest provenance/SHA-256/military-domain QC and canonical rendered PNG OCR gate."""
    ok_bytes = b"\xff\xd8\xff\xe0" + (b"\x00" * 64) + b"\xff\xd9"
    write_files({"assets/real/ch01/ok.jpg": ok_bytes})
    ok_sha = hashlib.sha256(ok_bytes).hexdigest()
    good_entry = {
        "path": "ch01/ok.jpg",
        "source_type": "remote",
        "source_category": "wikimedia",
        "source_domain": "upload.wikimedia.org",
        "source_url": "https://upload.wikimedia.org/wikipedia/commons/a/a1/Clean.jpg",
        "width": 7680,
        "height": 4320,
        "source_width": 7680,
        "source_height": 4320,
        "is_4k": True,
        "is_8k": True,
        "visual_verified": True,
        "screening_schema_version": 8,
        "vision_semantic_score": 0.90,
        "ocr_summary": "clean (0 flags, text_density=0.02)",
        "content_sha256": ok_sha,
        "subject_tag": "baghdad_architecture",
    }
    good_rep = qc_local.check_media_manifest_native_resolution(
        manifest_path=write_json("good_manifest.json", [good_entry]), repo_root=tmp_path, require_provenance=True
    )
    assert good_rep["ok"] is True and good_rep["violations"] == []
    legacy_path = write_json(
        "legacy_stamp_manifest.json", [{**good_entry, "screening_method": "visual_inspection_wave54d"}]
    )
    assert (
        qc_local.check_media_manifest_native_resolution(
            manifest_path=legacy_path, repo_root=tmp_path, require_provenance=True
        )["ok"]
        is False
    )
    bad_path = write_json(
        "bad_manifest.json",
        [
            {
                "path": "ch01/ok.jpg",
                "source_type": "remote",
                "source_category": "real_photo",
                "source_domain": "www.dvidshub.net",
                "source_url": "https://www.dvidshub.net/image/12345/soldier.jpg",
                "width": 3840,
                "height": 2160,
                "source_width": 3840,
                "source_height": 2160,
                "is_4k": True,
                "visual_verified": False,
                "content_sha256": "0" * 64,
                "subject_tag": "",
            }
        ],
    )
    assert_audit_violations(
        qc_local.check_media_manifest_native_resolution(
            manifest_path=bad_path, repo_root=tmp_path, require_provenance=True
        ),
        "blocked military domain",
        "visual_verified",
        "SHA-256 mismatch",
        "subject_tag",
    )
    assert not hasattr(qc_local, "check_rendered_png_visual_qc") and not hasattr(
        qc_local, "_check_rendered_png_ocr_foreign_text"
    )


def test_offline_qc_gates_live_and_injected_drift(tmp_path: Path):
    """Offline QC gates pass on live repo and fail deterministically on injected drift."""
    from pipeline import localization_and_publish as loc

    ep_dir = REPO_ROOT / "videos" / "iraq-digital-govt"
    label = "videos/iraq-digital-govt"
    assert qc_delivery._audit_caption_compiler_dry_run(REPO_ROOT, ep_dir, label, loc)["ok"] is True
    assert qc_delivery._audit_script_manifest_parity(ep_dir, label, loc)["ok"] is True
    drv_live = qc_delivery._audit_driver_word_cues(ep_dir, label)
    assert drv_live["ok"] is True and drv_live["checked_anchors"] >= 405
    assert qc_delivery._audit_title_en_parity(ep_dir, label)["ok"] is True
    syn_ep = tmp_path / "videos" / "iraq-digital-govt"
    (syn_ep / "chapters").mkdir(parents=True)
    (syn_ep / "captions").mkdir(parents=True)
    for fname in (
        "episode.json",
        "episode_config.py",
        "script-round36.txt",
        "script_segments.json",
        "localization_manifest.json",
        "metadata_seo.md",
    ):
        shutil.copy2(ep_dir / fname, syn_ep / fname)
    shutil.copy2(ep_dir / "chapters" / "drivers.py", syn_ep / "chapters" / "drivers.py")
    for cap in (ep_dir / "captions").glob("captions.*"):
        shutil.copy2(cap, syn_ep / "captions" / cap.name)
    (syn_ep / "script_ar_iq_v1.md").write_text("duplicate", encoding="utf-8")
    res_par = qc_delivery._audit_script_manifest_parity(syn_ep, label, loc)
    assert res_par["ok"] is False and any("script_ar_iq_v1.md" in e for e in res_par["violations"])
    (syn_ep / "script_ar_iq_v1.md").unlink()
    drv_txt = (syn_ep / "chapters" / "drivers.py").read_text(encoding="utf-8")
    (syn_ep / "chapters" / "drivers.py").write_text(
        drv_txt.replace("بالوثائق المنشورة", "نص كانون الثاني غير الموجود"), encoding="utf-8"
    )
    res_drv = qc_delivery._audit_driver_word_cues(syn_ep, label)
    assert res_drv["ok"] is False and any("نص كانون الثاني غير الموجود" in e for e in res_drv["violations"])
    ep_data = json.loads((syn_ep / "episode.json").read_text(encoding="utf-8"))
    ep_data["title_en"] = "A" * 75
    (syn_ep / "episode.json").write_text(json.dumps(ep_data), encoding="utf-8")
    res_title = qc_delivery._audit_title_en_parity(syn_ep, label)
    assert res_title["ok"] is False and any("title_en" in e for e in res_title["violations"])


def test_episode_facts_caveats_helper_passes_and_rejects_uncaveated(tmp_path: Path):
    """Reusable check_episode_facts_caveats() passes compliant shots and fails uncaveated 4,000 claims."""
    caveat_ep = tmp_path / "ep_caveat"
    (caveat_ep / "chapters").mkdir(parents=True)
    for fname in ("shots07_boycott.py", "shots09_science.py"):
        (caveat_ep / "chapters" / fname).write_text(
            "from episode_facts import MINISTRY_STAFF_LABEL_AR\nLABEL = MINISTRY_STAFF_LABEL_AR\n",
            encoding="utf-8",
        )
    ok_cav = qc_local.check_episode_facts_caveats(caveat_ep, repo_root=tmp_path)
    assert ok_cav["ok"] is True and ok_cav["violations"] == []
    (caveat_ep / "chapters" / "shots07_boycott.py").write_text('LABEL = "4,000 موظف"\n', encoding="utf-8")
    bad_cav = qc_local.check_episode_facts_caveats(caveat_ep, repo_root=tmp_path)
    assert bad_cav["ok"] is False and any("shots07_boycott.py" in e for e in bad_cav["violations"])


@pytest.mark.parametrize(
    ("raw_path", "expected"),
    [
        ("http://127.0.0.1/x.mp4", None),
        ("https://example.com/a.wav", None),
        ("concat:/etc/passwd", None),
        ("pipe:0", None),
        ("subfile,,start,0,end,100,,:http://169.254.169.254/latest/meta-data/", None),
        ("subfile,,start,0,end,100,,:/etc/passwd", None),
        ("file,follow,1:/etc/passwd", None),
        ("clip.mp4", "clip.mp4"),
        ("file:/tmp/clip.mp4", "file:/tmp/clip.mp4"),
        (r"C:\video.mp4", r"C:\video.mp4"),
        ("dir/a,b:c.mp4", "dir/a,b:c.mp4"),
        ("-clip.mp4", "./-clip.mp4"),
    ],
)
def test_ffmpeg_protocol_whitelist_paths(raw_path: str, expected: str | None):
    """safe_ffmpeg_io_path rejects unsafe protocols and normalizes safe local paths."""
    from pipeline import common

    if expected is None:
        with pytest.raises(ValueError, match="protocol"):
            common.safe_ffmpeg_io_path(raw_path)
    else:
        assert common.safe_ffmpeg_io_path(raw_path) == expected


def test_pipeline_protocol_isolation_symlink_and_audio_guards(tmp_path, repo_ast_cache):
    """CI warmup, Chromium isolation, symlink guard, captions, and audio flags."""
    from components import plates
    from pipeline import audio_master, build_video, captions, common

    assert not (REPO_ROOT / ".github" / "workflows" / "ci.yml").exists()
    wf_text = repo_ast_cache.get_text(REPO_ROOT / ".github" / "workflows" / "instant-merge.yml")
    assert "ci.yml" not in wf_text and "gh workflow run" not in wf_text
    asset_root = tmp_path / "assets_root"
    asset_root.mkdir()
    outside_img = tmp_path / "outside.jpg"
    outside_img.write_bytes(b"IMG")
    (asset_root / "escape.jpg").symlink_to(outside_img)
    (asset_root / "self_dir").symlink_to(asset_root)
    for bad_asset in (".", "./.", "./plate.jpg", "sub/./plate.jpg", "../outside.jpg", "escape.jpg", "self_dir"):
        with pytest.raises(ValueError):
            plates.resolve_contained_asset_path(asset_root, bad_asset)
    assert (
        plates.resolve_contained_asset_path(asset_root, "ch01/plate.jpg") == (asset_root / "ch01/plate.jpg").resolve()
    )
    iso_args = common.CHROMIUM_SVG_ISOLATION_ARGS
    assert any("localhost ~NOTFOUND" in a and "127.0.0.1 ~NOTFOUND" in a and "[::1] ~NOTFOUND" in a for a in iso_args)
    logo_p = tmp_path / "logo.png"
    common.atomic_write_bytes(logo_p, b"\x89PNG\r\n\x1a\nDATA")
    assert logo_p.read_bytes() == b"\x89PNG\r\n\x1a\nDATA"
    ep_tmp = tmp_path / "ep_sym"
    ep_tmp.mkdir()
    outside = tmp_path / "outside.py"
    outside.write_text("LOCALIZED_TITLE_EN = 'Escape'\n", encoding="utf-8")
    (ep_tmp / "episode_config.py").symlink_to(outside)
    with pytest.raises(ValueError, match="[Ss]ymlink"):
        episode.resolve_contained_episode_file(ep_tmp, "episode_config.py")
    assert captions._is_banned_line_end_word("في،") is True
    assert captions._is_banned_line_end_word("من.") is True
    assert captions._is_banned_line_end_word("العراق،") is False
    cue_err = captions.validate(
        [{"start": 0.0, "end": 2.0, "lines": ["مشاريع التحول في،", "العراق اليوم"]}], require_rtl_marks=False
    )
    assert any("banned function word" in msg and "في،" in msg for _, msg in cue_err)
    vf = audio_master._build_video_filter_chain(
        width=1920, height=1080, fps=60, pix_fmt="yuv420p", input_color_space="bt709", input_color_range="pc"
    )
    assert "in_range=full" in vf and "out_range=tv" in vf
    assert (
        audio_master._is_valid_loudnorm_stats(
            {"input_i": "-inf", "input_tp": "-inf", "input_lra": "0", "input_thresh": "-70", "target_offset": "0"}
        )
        is False
    )
    assert (
        audio_master._is_valid_loudnorm_stats(
            {
                "input_i": "-14.2",
                "input_tp": "-1.5",
                "input_lra": "4.0",
                "input_thresh": "-24.0",
                "target_offset": "0.2",
            }
        )
        is True
    )
    voice_wav = tmp_path / "v.wav"
    voice_wav.write_bytes(b"RIFF")
    mix_cmd = audio_master.build_dynamic_ducked_mix_cmd(
        voice_wav, tmp_path / "m.wav", duration=10.0, tts_mastering=True
    )
    fc_idx = mix_cmd.index("-filter_complex")
    assert "[0:a]" in mix_cmd[fc_idx + 1] and "highpass=" in mix_cmd[fc_idx + 1]
    assert build_video._build_cli_parser().parse_args([]).lossless_intermediates is True


def test_qc_local_cli_flags_manifest_screening_and_srt_chapters(
    tmp_path,
    monkeypatch: pytest.MonkeyPatch,
    write_json,
    live_wcag_contrast_audit,
    live_retention_pacing_audit,
    live_editorial_bidi_audit,
    live_channel_branding_audit,
):
    """Pure-Python: QC CLI flag rejection, skip-adjusted pytest score, manifest screening, stem guard, and SRT chapters.
    """
    from pipeline import sources_tool

    with pytest.raises(SystemExit) as exc_info:
        qc_local.parse_args(["--unknown-flag-xyz"])
    assert exc_info.value.code == 2
    for attr, val in (
        ("check_wcag_contrast", live_wcag_contrast_audit),
        ("check_retention_pacing", live_retention_pacing_audit),
        ("audit_episode_editorial_and_bidi_hygiene", live_editorial_bidi_audit),
        ("check_channel_branding", live_channel_branding_audit),
        ("check_clips_and_covers", {"name": "clips_and_covers", "ok": True, "detail": "cached"}),
        ("check_standards_readiness", {"ok": True, "violations": []}),
    ):
        monkeypatch.setattr(qc_local, attr, lambda *_a, _v=val, **_kw: _v)
    fake_pytest = SimpleNamespace(returncode=0, stdout="40 passed, 10 skipped in 1.2s\n", stderr="")
    gate = qc_local.evaluate_quality_gate(env={}, repo_root=REPO_ROOT, run_fn=lambda *a, **kw: fake_pytest)
    rp = next(b for b in gate["breakdown"] if b["name"] == "root_pytest")
    assert rp["ok"] is False and rp["points"] < rp["max_points"] and "10 skipped" in rp["detail"]
    mpath = write_json(
        tmp_path / "m.json",
        [
            {
                "path": "a.jpg",
                "source_url": "https://upload.wikimedia.org/wikipedia/commons/a/a1/A.jpg",
                "source_width": 2560,
                "source_height": 1440,
                "width": 2560,
                "height": 1440,
                "screening_passed": False,
                "visual_verified": True,
                "is_4k": False,
                "is_8k": False,
            }
        ],
    )
    assert_audit_violations(
        qc_local.check_media_manifest_native_resolution(manifest_path=mpath, repo_root=tmp_path),
        "3840x2160",
        "screening_passed=False",
    )
    sib_file = tmp_path / "sib.jpg"
    sib_file.write_bytes(b"fake")
    sib_cache = {"shared": {"file": str(sib_file), "meta": {"source_url": "https://example.org/a.jpg"}}}
    assert (
        media_selector._reuse_sibling_cache(
            "sub/shared.jpg",
            tmp_path / "out.jpg",
            "shared",
            sib_cache,
            manifest_index={"sub/shared.jpg": {"source_url": "https://example.org/b.jpg"}},
        )
        is None
    )
    resolved = sources_tool.resolve_chapters_from_srt(
        REPO_ROOT / "videos" / "iraq-digital-govt" / "captions" / "captions.ar.srt"
    )
    assert len(resolved) == len(sources_tool.CANONICAL_CHAPTERS)
    assert all(
        abs(episode.parse_timestamp_seconds(rt) - episode.parse_timestamp_seconds(ct)) <= 2
        for (ct, _), (rt, _) in zip(sources_tool.CANONICAL_CHAPTERS, resolved)
    )


@pytest.mark.requires_pil
def test_audit_rendered_pngs_rejects_blank_frame_tonal_std(tmp_path):
    """Blank solid-color rendered PNG fails visual_qc with tonal_std == 0.0."""
    from PIL import Image as pil_image

    blank_png = tmp_path / "blank_solid.png"
    pil_image.new("RGB", (640, 360), (18, 0, 43)).save(blank_png)
    blank_qc = qc_local.audit_rendered_pngs([blank_png])["results"][0]["visual_qc"]
    assert blank_qc["ok"] is False and blank_qc["tonal_std"] == 0.0
    assert any("blank/flat frame" in v for v in blank_qc["violations"])


def test_headless_png_fallback_portraits_freshness_and_aspect_ratio(
    tmp_path: Path, monkeypatch, live_portraits_audit, make_png_bytes, write_files, write_json
):
    """Headless PNG IHDR fallback without PIL, portrait geometry, clip freshness, and manifest aspect-ratio gate."""
    import importlib.util
    from pipeline import common

    png_hd = make_png_bytes(1280, 720, include_idat=False)
    ep_cfg_key = f"videos/{qc_local.DEFAULT_EPISODE_SLUG}/episode_config.py"
    write_files(
        {
            "clip_hd.png": png_hd,
            ep_cfg_key: 'PORTRAIT_REGISTRY = {"bad": "bad_landscape.png"}\n',
            "assets/people/bad_landscape.png": png_hd,
            "ep/clips/ch01_S01.png": png_hd,
            "ep/chapters/shots01_demo.py": "class S01: pass\n",
        }
    )
    clip_png = tmp_path / "clip_hd.png"
    assert common.read_png_dimensions(clip_png) == (1280, 720)
    orig_find_spec = importlib.util.find_spec
    monkeypatch.setattr(
        importlib.util, "find_spec", lambda name, *a, **kw: None if name == "PIL" else orig_find_spec(name, *a, **kw)
    )
    rec = qc_local._inspect_clip_png_single_pass(clip_png, check_flat_background=True, check_visual_qc=True)
    assert (rec["width"], rec["height"]) == (1280, 720) and rec["visual_qc"] is None
    assert live_portraits_audit["ok"] is True
    assert_audit_violations(qc_local.audit_portraits(repo_root=tmp_path), "malformed portrait geometry")
    ep_dir = tmp_path / "ep"
    os.utime(ep_dir / "clips" / "ch01_S01.png", (1_000_000, 1_000_000))
    os.utime(ep_dir / "chapters" / "shots01_demo.py", (1_000_500, 1_000_500))
    fresh_warn = qc_local.check_clip_freshness(episode_dir=ep_dir, repo_root=tmp_path, strict=False)
    assert fresh_warn["ok"] is True and fresh_warn["status"] == "WARN" and fresh_warn["warnings"]
    assert qc_local.check_clip_freshness(episode_dir=ep_dir, repo_root=tmp_path, strict=True)["ok"] is False
    mpath = write_json(
        tmp_path / "manifest_ar.json",
        [
            make_manifest_entry(
                path="sq.jpg",
                source_url="https://upload.wikimedia.org/wikipedia/commons/a/a1/Sq.jpg",
                source_width=4000,
                source_height=4000,
                width=4000,
                height=4000,
                is_4k=True,
                is_8k=False,
            )
        ],
    )
    assert_audit_violations(
        qc_local.check_media_manifest_native_resolution(manifest_path=mpath, repo_root=tmp_path), "aspect ratio"
    )


def test_static_ast_rotated_text_and_ffprobe_io_guards(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, write_files):
    """AST rotated-Arabic/missing-icon audit and ffprobe -i path sanitization guards."""
    import inspect
    from pipeline import build_video, common

    long_ar = "العراق الرقمي والهوية الموحدة " * 6
    bad_shot_src = (
        "class S01Bad(ShotScene):\n"
        "    def construct(self):\n"
        '        ar("عنوان").rotate(0.2)\n'
        f'        msg = "{long_ar}"\n'
        '        icon_label_block("x", icon_name="nonexistent-icon-xyz")\n'
    )
    write_files(
        {
            "assets/icons/bank2.svg": "<svg/>",
            "bad_ep/chapters/shots01_bad.py": bad_shot_src,
        }
    )
    ast_res = qc_local.audit_static_scene_and_rtl_ast(episode_dir=tmp_path / "bad_ep", repo_root=tmp_path)
    assert ast_res["ok"] is False and ast_res["layout_icon_violations"] >= 3
    assert inspect.signature(build_video.render_smoke_stills).parameters["out_dir"].default is None
    assert not common.safe_ffmpeg_io_path("-vf", label="ffprobe path").startswith("-")
    with pytest.raises(ValueError):
        common.safe_ffmpeg_io_path("http://127.0.0.1/evil.mp4", label="ffprobe path")
    assert any(a.startswith("--host-resolver-rules=MAP * ~NOTFOUND") for a in common.CHROMIUM_SVG_ISOLATION_ARGS)
    captured_cmds: list[list[str]] = []

    def _cap_runner(cmd, **_kw):
        cmd_s = [str(x) for x in cmd]
        captured_cmds.append(cmd_s)
        out = (
            json.dumps({"format": {"duration": "1.5"}, "streams": [{"codec_type": "video", "duration": "1.5"}]})
            if "json" in cmd_s
            else "1.5\n"
        )
        return subprocess.CompletedProcess(cmd_s, 0, stdout=out, stderr="")

    assert common.ffprobe_field("-vf", "format=duration", runner=_cap_runner) == "1.5"
    assert common.ffprobe_json("-vf", show_format=True, runner=_cap_runner)["format"]["duration"] == "1.5"
    monkeypatch.setattr(common, "run_subprocess", _cap_runner)
    assert common.probe_media("-vf")["duration"] == 1.5 and len(captured_cmds) == 3
    assert all("--" not in c and c[c.index("-i") + 1] == "./-vf" for c in captured_cmds)
    assert (
        common.ffprobe_json("clip.mp4", check=False, runner=lambda c, **_k: subprocess.CompletedProcess(c, 1, "", ""))
        == {}
    )
    monkeypatch.undo()
    if shutil.which("ffmpeg") and shutil.which("ffprobe"):
        sample_mp4 = tmp_path / "probe_real.mp4"
        subprocess.run(
            [
                "ffmpeg",
                "-hide_banner",
                "-y",
                "-f",
                "lavfi",
                "-i",
                "color=c=black:s=64x64:d=0.1",
                "-frames:v",
                "1",
                str(sample_mp4),
            ],
            check=True,
            capture_output=True,
            timeout=30,
        )
        assert common.probe_media(sample_mp4)["video"] is not None


def test_ssrf_manifest_track_c2pa_and_workflow_security_guards(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, repo_ast_cache, write_files
):
    """SSRF internal-host blocking, manifest track containment, C2PA dash-path resolution, and workflow guards."""
    import socket
    from pipeline import localization_and_publish

    monkeypatch.setattr(
        socket,
        "getaddrinfo",
        lambda *_a, **_kw: (_ for _ in ()).throw(AssertionError("DNS lookup must not be triggered")),
    )
    for bad_host in (
        "metadata.google.internal",
        "metadata.goog",
        "api.internal",
        "printer.lan",
        "router.home.arpa",
        "corp.intranet",
        "ip6-localhost",
        "intranet",
    ):
        with pytest.raises(ValueError, match="SSRF blocked"):
            media_selector.resolve_and_validate_ai_url(f"https://{bad_host}/v1", resolve_dns=True)
    monkeypatch.undo()
    write_files({"ep_manifest/captions.ar.ttml": "<tt/>", "secret.txt": "secret", "-help.mp4": b"fake-mp4-no-c2pa"})
    manifest_dir = tmp_path / "ep_manifest"
    manifest_path = manifest_dir / "localization_manifest.json"
    assert (
        localization_and_publish._resolve_manifest_track_path("captions.ar.ttml", manifest_path)
        == (manifest_dir / "captions.ar.ttml").resolve()
    )
    (manifest_dir / "escape.ttml").symlink_to(tmp_path / "secret.txt")
    for bad_track in (None, 123, "", "   ", "bad\x00.ttml", "/etc/passwd", "../../../../etc/passwd", "escape.ttml"):
        with pytest.raises(ValueError):
            localization_and_publish._resolve_manifest_track_path(bad_track, manifest_path)
    ttml_errors: list[str] = []
    assert (
        localization_and_publish._verify_manifest_ttml_tracks(
            {"ar_ttml": "/etc/passwd", "en_ttml": "../../../../etc/passwd"}, manifest_path, ttml_errors
        )
        is False
    )
    assert len(ttml_errors) == 2 and all("Invalid" in e for e in ttml_errors)
    c2pa_cmds: list[list[str]] = []
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(shutil, "which", lambda name: "/usr/bin/c2patool" if name == "c2patool" else None)
    monkeypatch.setattr(
        qc_delivery,
        "_common_run_subprocess",
        lambda cmd, **_kw: c2pa_cmds.append([str(x) for x in cmd]) or subprocess.CompletedProcess(cmd, 1, "", ""),
    )
    assert qc_local.inspect_c2pa_provenance_readiness("-help.mp4")["ok"] is True and len(c2pa_cmds) == 1
    assert c2pa_cmds[0][1] == str((tmp_path / "-help.mp4").resolve()) and not c2pa_cmds[0][1].startswith("-")
    monkeypatch.undo()
    assert not (REPO_ROOT / ".github" / "workflows" / "ci.yml").exists()
    im_yml = repo_ast_cache.get_text(REPO_ROOT / ".github" / "workflows" / "instant-merge.yml")
    assert "branches: [main]" in im_yml and "github.event.pull_request.base.ref == 'main'" in im_yml
    assert "warm_main_ci_cache" not in im_yml and "wait_for_ci_checks" not in im_yml


@pytest.mark.requires_pil
@pytest.mark.requires_numpy
def test_fused_finish_plate_image_and_fast_blur_masks():
    """Fused finish_plate_image and fast_gaussian_blur in rounded_mask/shadow_layer preserve geometry and vignette."""
    from PIL import Image as pil_image
    from components import plates as plates_mod

    sample_img = pil_image.new("RGB", (640, 360), (90, 110, 140))
    pil_out = plates_mod.finish_plate_image(sample_img)
    assert pil_out.size == sample_img.size and pil_out.mode == sample_img.mode
    assert sum(pil_out.getpixel((320, 180))) > sum(pil_out.getpixel((320, 355)))
    rm = plates_mod.rounded_mask(160, 90, 12, blur=4)
    sh = plates_mod.shadow_layer(160, 90, 12, blur=4, alpha=180)
    assert rm.size == (160, 90) and sh.size[0] >= 160 and sh.size[1] >= 90


def test_apca_wcag_contrast_and_safe_margin_constants(live_wcag_contrast_audit):
    """APCA perceptual contrast, WCAG 2.2 AA, and EBU R95 / SMPTE ST 2046-1 safe margin constants."""
    assert abs(qc_local.apca_contrast_lc("#FFFFFF", "#12002B")) >= 100.0
    assert qc_local.apca_ok("#FFFFFF", "#12002B", large_title=False) is True
    assert qc_local.apca_ok("#56B4E9", "#12002B", large_title=True) is True
    assert qc_local.apca_ok("#444444", "#12002B", large_title=False) is False
    apca_pairs = qc_local.validate_apca_contrast_pairs()
    assert len(apca_pairs) >= 20
    wcag_gate = live_wcag_contrast_audit
    assert (
        wcag_gate["ok"] is True
        and wcag_gate["main_pairs"] >= 50
        and wcag_gate["apca_pairs"] == len(apca_pairs)
        and "APCA" in wcag_gate["detail"]
    )
    assert qc_local.SAFE_MARGIN_STANDARDS == ("EBU R95", "SMPTE ST 2046-1")
    assert qc_local.SAFE_MARGIN_SIDE_FRAC == 0.10 and qc_local.SAFE_WIDTH_FRAC == 0.80
    assert qc_local.LOSSLESS_IMAGE_FORMAT == "PNG"
    assert not hasattr(qc_local, "THUMBNAIL_DIMENSIONS")


@pytest.mark.requires_pil
def test_safe_margin_visual_qc_clean_and_breach_plates(tmp_path):
    """Verify EBU R95 / SMPTE ST 2046-1 visual QC passes clean plates and flags margin breaches."""
    from PIL import Image, ImageDraw

    clean_png = tmp_path / "clean_plate.png"
    if shutil.which("ffmpeg"):
        subprocess.run(
            [
                "ffmpeg",
                "-hide_banner",
                "-y",
                "-f",
                "lavfi",
                "-i",
                "color=c=#12002B:s=320x180:d=0.1",
                "-vf",
                "drawbox=x=80:y=45:w=160:h=80:color=#F4F6FA:t=8",
                "-frames:v",
                "1",
                str(clean_png),
            ],
            check=True,
            capture_output=True,
            timeout=30,
        )
    if clean_png.exists():
        with Image.open(clean_png) as opened_clean:
            im_clean = opened_clean.copy()
    else:
        im_clean = Image.new("RGB", (320, 180), (18, 0, 43))
        ImageDraw.Draw(im_clean).rectangle([80, 45, 239, 124], outline=(244, 246, 250), width=8)
        im_clean.save(clean_png, format="PNG")
    vis_clean = qc_local._evaluate_png_visual_qc(im_clean, clean_png)
    assert (
        vis_clean["safe_margin_standards"] == ("EBU R95", "SMPTE ST 2046-1")
        and vis_clean["safe_width_frac"] == 0.80
        and vis_clean["ok"] is True
    )
    im_breach = im_clean.copy()
    breach_png = tmp_path / "breach_plate.png"
    ImageDraw.Draw(im_breach).rectangle([305, 45, 319, 135], fill=(255, 255, 255))
    im_breach.save(breach_png, format="PNG")
    vis_breach = qc_local._evaluate_png_visual_qc(im_breach, breach_png)
    assert vis_breach["ok"] is False and any("EBU R95 / SMPTE ST 2046-1" in v for v in vis_breach["violations"])


def test_vmaf_perceptual_hook_and_sc147_speech_sfx_separation(tmp_path, monkeypatch):
    """VMAF optional perceptual hook (pass/fail/skip) and WCAG 2.2 SC 1.4.7 speech-to-SFX separation."""
    probe_sdr = {
        "streams": [
            {
                "codec_type": "video",
                "codec_name": "h264",
                "profile": "High",
                "level": 42,
                "width": 1920,
                "height": 1080,
                "r_frame_rate": "60/1",
                "field_order": "progressive",
                "pix_fmt": "yuv420p",
                "color_space": "bt709",
                "color_primaries": "bt709",
                "color_transfer": "bt709",
                "color_range": "tv",
                "duration": "2.0",
                "bit_rate": "10000000",
            },
            {"codec_type": "audio", "codec_name": "aac", "profile": "LC", "sample_rate": "48000", "duration": "2.0"},
        ],
        "format": {"duration": "2.0"},
    }
    res_vmaf_pass = qc_local.evaluate_export_media(
        probe_sdr, profile="facebook", vmaf_info={"available": True, "skipped": False, "score": 96.4, "min_vmaf": 93.0}
    )
    assert res_vmaf_pass["checks"]["video_vmaf"]["ok"] is True and res_vmaf_pass["metrics"]["vmaf_score"] == 96.4
    assert (
        qc_local.evaluate_export_media(
            probe_sdr,
            profile="facebook",
            vmaf_info={"available": True, "skipped": False, "score": 81.2, "min_vmaf": 93.0},
        )["checks"]["video_vmaf"]["ok"]
        is False
    )
    assert (
        qc_local.evaluate_export_media(
            probe_sdr,
            profile="facebook",
            vmaf_info={"available": False, "skipped": True, "score": None, "min_vmaf": 93.0},
        )["checks"]["video_vmaf"]["ok"]
        is True
    )
    dummy_a, dummy_b = tmp_path / "a.mp4", tmp_path / "b.mp4"
    dummy_a.write_bytes(b"0")
    dummy_b.write_bytes(b"0")
    monkeypatch.setattr(qc_local, "ffmpeg_supports_libvmaf", lambda *a, **k: False)
    skipped = qc_local.measure_video_vmaf(dummy_a, dummy_b)
    assert skipped["available"] is False and skipped["skipped"] is True and skipped["ok"] is True
    assert (
        qc_local.evaluate_export_media(probe_sdr, profile="facebook", speech_sfx_separation_db=21.5)["checks"][
            "audio_speech_sfx_separation"
        ]["ok"]
        is True
    )
    assert (
        qc_local.evaluate_export_media(probe_sdr, profile="facebook", speech_sfx_separation_db=14.0)["checks"][
            "audio_speech_sfx_separation"
        ]["ok"]
        is False
    )


def test_wcag30_dual_contrast_enforced_gate(live_wcag_30_audit):
    """Verify enforced dual WCAG 2.2 AA/AAA + WCAG 3.0 APCA contrast gate."""
    from components import tokens as tok

    assert tok.APCA_LC_FLUENT_BODY == 75.0
    assert tok.apca_contrast_ok(tok.C.TEXT, tok.C.BG, fluent=True) is True
    assert tok.apca_contrast_ok(tok.C.ACCENT, tok.C.BG, fluent=True) is False
    assert abs(tok.apca_contrast(tok.ensure_contrast(tok.C.ACCENT, tok.C.BG, fluent=True), tok.C.BG)) >= 75.0
    assert tok.validate_wcag30_hierarchy(tok.SIZE.headline, tok.SIZE.subhead, focal_groups=2)["ok"] is True
    assert tok.validate_wcag30_hierarchy(40, 42, focal_groups=2)["ok"] is False
    assert qc_local.APCA_FLUENT_BODY_MIN_LC == 75.0
    assert qc_local.apca_ok("#FFFFFF", "#12002B", fluent_body=True) is True
    assert qc_local.apca_ok("#80C7EE", "#12002B", fluent_body=True) is False
    w30 = live_wcag_30_audit
    assert (
        w30["ok"] is True and w30["standard"] == "W3C WCAG 3.0 Working Draft" and "WCAG 2.2" in w30["paired_baseline"]
    )
    assert "apca_advisory_only" not in w30 and "apca_advisory_only" not in qc_local.WCAG_30_STANDARDS
    assert w30["fluent_body_pairs"] >= 2 and w30["cognitive_budget"]["max_focal_groups"] == 3


def test_sdr_bt709_color_readiness_and_export_evaluation():
    """Verify SDR ITU-R BT.709 color management readiness and export probe evaluation."""
    cm = qc_local.inspect_color_management_readiness()
    assert cm["ok"] is True and cm["standard"] == "ITU-R BT.709" and cm["pix_fmt"] == "yuv420p"
    assert cm["color_range"] == "tv"
    assert cm["profiles"]["youtube-8k60"]["ok"] is True and cm["profiles"]["facebook-1080p60"]["ok"] is True
    probe_sdr = {
        "streams": [
            {
                "codec_type": "video",
                "codec_name": "hevc",
                "codec_tag_string": "hvc1",
                "profile": "Main",
                "level": 186,
                "width": 7680,
                "height": 4320,
                "r_frame_rate": "60/1",
                "avg_frame_rate": "60/1",
                "sample_aspect_ratio": "1:1",
                "display_aspect_ratio": "16:9",
                "chroma_location": "left",
                "field_order": "progressive",
                "pix_fmt": "yuv420p",
                "color_space": "bt709",
                "color_primaries": "bt709",
                "color_transfer": "bt709",
                "color_range": "tv",
                "duration": "2.0",
                "bit_rate": "80000000",
            },
            {
                "codec_type": "audio",
                "codec_name": "aac",
                "profile": "LC",
                "sample_rate": "48000",
                "channels": 2,
                "bit_rate": "384000",
                "duration": "2.0",
            },
        ],
        "format": {"duration": "2.0"},
    }
    qc_sdr = qc_local.evaluate_export_media(probe_sdr, profile="youtube-8k60")
    assert qc_sdr["ok"] is True and qc_sdr["checks"]["color_bt709"]["ok"] is True
    assert not any(k in qc_sdr["checks"] for k in ("color_bt2100_3", "hdr_smpte_st_2086", "hdr_smpte_st_2094_40"))


def test_canonical_video_and_audio_codec_readiness(make_ffprobe_payload):
    """Verify canonical video codec fallback chain and audio codec readiness per platform."""
    codec_caps = qc_local.detect_experimental_video_codecs()
    assert codec_caps["hevc_main"]["encoder"] == "libx265"
    assert set(codec_caps.keys()) == {
        "ok",
        "status",
        "ffmpeg_available",
        "violations",
        "hevc_main",
        "youtube_fallback_chain",
        "youtube_optional_mezzanine",
        "facebook_canonical_codec",
    }
    assert codec_caps["youtube_fallback_chain"] == ("libx265",) and codec_caps["facebook_canonical_codec"] == "libx264"
    yt_probe = make_ffprobe_payload(7680, 4320, 186, 80_000_000, hevc=True)
    fb_probe = make_ffprobe_payload(1920, 1080, 42, 10_000_000, hevc=False)
    av1_yt = {**yt_probe, "streams": [{**yt_probe["streams"][0], "codec_name": "av1"}, yt_probe["streams"][1]]}
    av1_fb = {**fb_probe, "streams": [{**fb_probe["streams"][0], "codec_name": "av1"}, fb_probe["streams"][1]]}
    assert qc_local.evaluate_export_media(av1_yt, profile="youtube-8k60")["checks"]["video_codec"]["ok"] is False
    assert qc_local.evaluate_export_media(fb_probe, profile="facebook-1080p60")["ok"] is True
    assert qc_local.evaluate_export_media(av1_fb, profile="facebook-1080p60")["checks"]["video_codec"]["ok"] is False
    probe_opus = {"streams": [{"codec_type": "audio", "codec_name": "opus", "profile": "", "sample_rate": "48000"}]}
    opus_arch = qc_local.inspect_audio_codec_readiness(probe_opus, platform="archival")
    assert (
        opus_arch["ok"] is True
        and opus_arch["is_opus"] is True
        and ("xhe" + "_aac_support") not in opus_arch
        and ("is_xhe" + "_aac") not in opus_arch
    )
    assert qc_local.inspect_audio_codec_readiness(probe_opus, platform="youtube")["ok"] is False
    assert qc_local.inspect_audio_codec_readiness(probe_opus, platform="facebook")["ok"] is False
    assert qc_local.inspect_audio_codec_readiness(yt_probe, platform="youtube")["ok"] is True


def test_experimental_image_format_guards_and_ttml10_qc(tmp_path, write_files):
    """Verify JXL/AVIF image format guards by directory and TTML 1.0 XML validation."""
    from pipeline import captions

    write_files(
        {
            "plates/sample.jxl": b"\xff\x0a" + b"\x00" * 16,
            "plates/sample.avif": b"\x00\x00\x00\x1cftypavif\x00\x00\x00\x00avif",
            "clips/shot.jxl": b"\xff\x0a" + b"\x00" * 16,
            "clips/shot.png": b"\x89PNG\r\n\x1a\n" + b"\x00" * 16,
        }
    )
    jxl_plate = qc_local.inspect_experimental_image_format(tmp_path / "plates" / "sample.jxl")
    avif_plate = qc_local.inspect_experimental_image_format(tmp_path / "plates" / "sample.avif")
    assert jxl_plate["format"] == "JXL" and jxl_plate["ok"] is True
    assert avif_plate["format"] == "AVIF" and avif_plate["ok"] is True
    assert qc_local.inspect_experimental_image_format(tmp_path / "clips" / "shot.jxl")["ok"] is False
    assert qc_local.inspect_experimental_image_format(tmp_path / "clips" / "shot.png")["ok"] is True
    ar_ttml = captions.render_ttml_xml(
        [{"start": 0.0, "end": 2.0, "lines": ["اختبار المعيار TTML 1.0"]}], language="ar"
    )
    res_ttml = qc_local.validate_ttml_xml(ar_ttml)
    assert res_ttml["ok"] is True and res_ttml["ttml_version"] == "TTML 1.0"
    en_ttml = captions.render_ttml_xml([{"start": 0.0, "end": 2.0, "lines": ["TTML 1.0 English"]}], language="en")
    assert qc_local.validate_ttml_xml(en_ttml, require_rtl_marks=False)["ok"] is True


def test_security_svg_and_64mp_decompression_bomb_cap(tmp_path: Path):
    """Pure-Python: common.sanitize_svg_markup(reject_dtd=True) & common.safe_open_image 64MP header cap."""
    from pipeline import common

    for bad_dtd in (
        '<!DOCTYPE svg [<!ENTITY xxe SYSTEM "file:///etc/passwd">]><svg xmlns="http://www.w3.org/2000/svg"/>',
        '<!ENTITY boom "payload"><svg xmlns="http://www.w3.org/2000/svg"/>',
    ):
        with pytest.raises(ValueError):
            common.sanitize_svg_markup(bad_dtd, reject_dtd=True)
    dirty_svg = (
        '<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink">'
        '<defs><circle id="dot" r="4"/></defs>'
        "<script>alert('xss')</script>"
        '<use xlink:href="https://evil.example/sprite.svg#a"/>'
        '<use href="file:///etc/passwd"/>'
        '<a href="http://evil.example/phish"><rect width="10" height="10"/></a>'
        '<use href="#dot"/>'
        "</svg>"
    )
    clean_svg = common.sanitize_svg_markup(dirty_svg, reject_dtd=True)
    lower = clean_svg.lower()
    assert "<script" not in lower and "evil.example" not in lower and "file://" not in lower and "#dot" in clean_svg

    def _write_png_hdr(path: Path, w: int, h: int) -> Path:
        ihdr = struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)
        path.write_bytes(b"\x89PNG\r\n\x1a\n" + struct.pack(">I", 13) + b"IHDR" + ihdr + b"\x00\x00\x00\x00")
        return path

    bomb_64m = _write_png_hdr(tmp_path / "bomb_64m.png", 8001, 8001)
    with pytest.raises(ValueError, match="max pixel cap"):
        common.safe_open_image(bomb_64m, max_pixels=64_000_000)
    bomb_400m = _write_png_hdr(tmp_path / "bomb_400m.png", 20000, 20000)
    with pytest.raises(ValueError, match="max pixel cap"):
        common.safe_open_image(bomb_400m, max_pixels=64_000_000)
    with pytest.raises(ValueError, match="positive"):
        common.safe_open_image(bomb_64m, max_pixels=0)


@pytest.mark.requires_pil
def test_safe_open_image_loads_valid_png_under_cap(tmp_path: Path):
    """common.safe_open_image opens a valid PNG within the 64 MP cap."""
    from PIL import Image as pil_image
    from pipeline import common

    small_png = tmp_path / "small.png"
    pil_image.new("RGB", (64, 36), (18, 0, 43)).save(small_png)
    with common.safe_open_image(small_png, max_pixels=64_000_000) as im:
        assert (im.width, im.height) == (64, 36)


def test_wired_standards_readiness_and_export_hvc1_xpsnr_c2pa():
    """Wired check_standards_readiness and evaluate_export_media hvc1/SDR/XPSNR/C2PA enforcement."""
    assert qc_local.AUDIO_LOUDNESS_STANDARDS == ("ITU-R BS.1770-6", "EBU R128")
    assert "ITU-R BS.1770-5" not in qc_local.AUDIO_LOUDNESS_STANDARDS
    assert qc_local.CANONICAL_EXPORT_PROFILES["youtube-8k60"]["video_tag"] == "hvc1"
    std_rep = qc_local.check_standards_readiness(repo_root=REPO_ROOT)
    assert std_rep["ok"] is True and std_rep["wcag_3_0"]["ok"] is True and std_rep["color_management"]["ok"] is True
    assert std_rep["iso_9241_ergonomics"]["ok"] is True
    assert std_rep["video_codecs"]["hevc_main"]["encoder"] == "libx265"
    assert (
        std_rep["video_codecs"]["hevc_main"]["profile"] == "Main"
        and std_rep["video_codecs"]["hevc_main"]["pix_fmt"] == "yuv420p"
    )
    assert std_rep["audio_codecs"]["mandatory_delivery_codec"] == "AAC-LC 48 kHz"
    assert std_rep["c2pa_provenance"]["ok"] is True and std_rep["lossless_images_checked"] >= 140
    probe_sdr = {
        "streams": [
            {
                "codec_type": "video",
                "codec_name": "hevc",
                "codec_tag_string": "hvc1",
                "profile": "Main",
                "level": 186,
                "width": 7680,
                "height": 4320,
                "r_frame_rate": "60/1",
                "avg_frame_rate": "60/1",
                "sample_aspect_ratio": "1:1",
                "display_aspect_ratio": "16:9",
                "chroma_location": "left",
                "field_order": "progressive",
                "pix_fmt": "yuv420p",
                "color_space": "bt709",
                "color_primaries": "bt709",
                "color_transfer": "bt709",
                "color_range": "tv",
                "duration": "2.0",
                "bit_rate": "80000000",
            },
            {
                "codec_type": "audio",
                "codec_name": "aac",
                "profile": "LC",
                "sample_rate": "48000",
                "channels": 2,
                "bit_rate": "384000",
                "duration": "2.0",
            },
        ],
        "format": {"duration": "2.0"},
    }
    ok_sdr = qc_local.evaluate_export_media(
        probe_sdr,
        xpsnr_info={"available": True, "skipped": False, "score": 45.2, "min_xpsnr": 40.0},
        c2pa_info=qc_local.inspect_c2pa_provenance_readiness(),
        profile="youtube-8k60",
    )
    assert ok_sdr["ok"] is True
    assert all(ok_sdr["checks"][k]["ok"] for k in ("video_codec_tag", "color_bt709", "video_xpsnr", "c2pa_provenance"))
    probe_hev1 = {
        "streams": [{**probe_sdr["streams"][0], "codec_tag_string": "hev1"}, probe_sdr["streams"][1]],
        "format": {"duration": "2.0"},
    }
    bad_tag = qc_local.evaluate_export_media(
        probe_hev1,
        xpsnr_info={"available": True, "skipped": False, "score": 31.5, "min_xpsnr": 40.0},
        profile="youtube-8k60",
    )
    assert (
        bad_tag["ok"] is False
        and bad_tag["checks"]["video_codec_tag"]["ok"] is False
        and bad_tag["checks"]["video_xpsnr"]["ok"] is False
    )


def test_dual_wcag22_apca_enforcement_and_headless_tool_resilience(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, live_wcag_contrast_audit
):
    """Dual WCAG 2.2 + APCA enforcement and headless resilience when ffmpeg/ffprobe/c2patool are missing."""
    from components import tokens as tok

    assert qc_local.apca_ok("#FFFFFF", "#12002B", fluent_body=True) is True
    assert qc_local.apca_ok("#777777", "#12002B", heading=True) is False
    assert qc_local.apca_ok("#999999", "#12002B", fluent_body=True) is False
    wcag_pass_apca_miss = SimpleNamespace(
        BG="#12002B",
        SURFACE="#1A0A35",
        INDIGO="#221045",
        DANGER="#5A1020",
        DANGER_DEEP="#3E0814",
        TEXT="#00B383",
        CREAM="#00B383",
        TEXT_MUTED="#00B383",
        ACCENT="#00B383",
        WARN="#00B383",
        GOOD="#00B383",
        BAD="#00B383",
        DANGER_LIGHT="#00B383",
        DATA=("#00B383",),
    )
    with pytest.raises(ValueError, match="APCA contrast failures"):
        qc_local.validate_apca_contrast_pairs(palette=wcag_pass_apca_miss)
    with pytest.raises(ValueError, match="APCA/WCAG contrast failures"):
        tok.validate_all_apca_pairs(palette=wcag_pass_apca_miss)
    low_wcag_palette = SimpleNamespace(
        BG="#12002B",
        SURFACE="#1A0A35",
        INDIGO="#221045",
        DANGER="#5A1020",
        DANGER_DEEP="#3E0814",
        TEXT="#555555",
        CREAM="#555555",
        TEXT_MUTED="#555555",
        ACCENT="#555555",
        WARN="#555555",
        GOOD="#555555",
        BAD="#555555",
        DANGER_LIGHT="#555555",
        TRACK="#333333",
        BORDER="#333333",
        DATA=("#555555",),
    )
    with pytest.raises(ValueError, match="WCAG contrast failures"):
        tok.validate_all_wcag_pairs(palette=low_wcag_palette)
    wcag_check = live_wcag_contrast_audit
    assert (
        wcag_check["ok"] is True
        and wcag_check["main_pairs"] > 0
        and wcag_check["apca_pairs"] > 0
        and "apca_advisory_only" not in wcag_check["wcag_3_0"]
    )
    monkeypatch.setattr(
        qc_local.subprocess, "run", lambda *_a, **_kw: (_ for _ in ()).throw(FileNotFoundError("binary missing"))
    )
    monkeypatch.setattr(qc_local.shutil, "which", lambda *_a, **_kw: None)
    img_a = tmp_path / "a.png"
    img_a.write_bytes(b"\x89PNG\r\n\x1a\n" + b"\x00" * 16)
    assert qc_local.inspect_c2pa_provenance_readiness()["ok"] is True
    assert not hasattr(qc_local, "_probe_export_hdr_side_data")
    assert qc_local.detect_experimental_video_codecs()["hevc_main"]["available"] is False
    with pytest.raises(RuntimeError, match="ffprobe binary not found"):
        qc_local._probe_export_streams(img_a)


def test_editorial_bidi_hygiene_and_pytest_skip_rate_parsing(
    tmp_path: Path,
    patch_attrs,
    write_files,
    live_editorial_bidi_audit,
    live_wcag_contrast_audit,
    live_retention_pacing_audit,
    live_channel_branding_audit,
    repo_ast_cache,
):
    """Static editorial/BiDi hygiene gate and ANSI-aware pytest skip-rate parsing."""
    assert live_editorial_bidi_audit["ok"] is True, live_editorial_bidi_audit["violations"]
    v36_txt = repo_ast_cache.get_text(REPO_ROOT / "videos" / "iraq-digital-govt" / "verification-round36.md")
    assert (
        not re.search(r"[\u067E\u0686\u06AF\u0698\u06A4]", v36_txt) and "وزارة الحوكمة والاقتصاد الرقمي" not in v36_txt
    )
    assert not re.search(
        r"على\s+(?:ال)?محك|على\s+هلاك",
        repo_ast_cache.get_text(REPO_ROOT / "videos" / "iraq-digital-govt" / "media_themes.json"),
    )
    syn_ep = tmp_path / "videos" / "demo"
    (syn_ep / "captions").mkdir(parents=True)
    write_files(
        {
            "episode.json": (
                '{"slug": "demo", "title_ar": "حلقة تجريبية", "chapters": [], "editorial_rules": {"forbidden_terms": '
                '[{"pattern": "وزارة\\\\s+الحوكمة\\\\s+والاقتصاد\\\\s+الرقمي", "label": "legacy ministry name \'وزارة '
                'الحوكمة والاقتصاد الرقمي\'", "replacement": "وزارة الاقتصاد الرقمي"}]}}'
            ),
            "chapters/shots01_ok.py": (
                'class S01Ok(ShotScene):\n    LABEL = "شركة Commercis البريطانية وخدمات كوكل و WooCommerce بنسبة 88%"\n'
            ),
        },
        root=syn_ep,
    )
    assert qc_local.audit_episode_editorial_and_bidi_hygiene(episode_dir=syn_ep, repo_root=tmp_path)["ok"] is True
    write_files(
        {
            "chapters/shots02_bad.py": (
                'class S02Bad(ShotScene):\n    A = "تطبيق گيم وپورتال"\n    B = "وزارة الحوكمة والاقتصاد الرقمي"\n'
                '    C = "المستقبل على المحك"\n    D = "خدمات غوغل ومنصة ووكوميرس"\n'
                '    E = "نسبة %88 بتاريخ 2025/11/03 في بغداد"\n'
            )
        },
        root=syn_ep,
    )
    assert_audit_violations(
        qc_local.audit_episode_editorial_and_bidi_hygiene(episode_dir=syn_ep, repo_root=tmp_path),
        "Persian Arabic letter",
        "legacy ministry name",
        "doom/clickbait",
        "غوغل",
        "WooCommerce",
        "broken numeric percentage",
        "reversed numeric date",
    )
    noisy_ansi = (
        "tests/a.py::test_one PASSED  # logged 0 skipped earlier\n"
        "\x1b[32m42 passed\x1b[0m, \x1b[33m3 skipped\x1b[0m in 4.12s\n"
    )
    assert qc_local._parse_pytest_counts(noisy_ansi) == (42, 3) and qc_local._parse_pytest_counts(
        "5 skipped in 0.12s\n"
    ) == (0, 5)
    assert qc_local._parse_pytest_counts("tests/a.py::test_x PASSED\ntests/a.py::test_y SKIPPED\n") == (1, 1)
    patch_attrs(
        qc_local,
        {
            "check_wcag_contrast": lambda **_kw: live_wcag_contrast_audit,
            "check_retention_pacing": lambda **_kw: live_retention_pacing_audit,
            "audit_episode_editorial_and_bidi_hygiene": lambda **_kw: live_editorial_bidi_audit,
            "check_channel_branding": lambda **_kw: live_channel_branding_audit,
            "check_clips_and_covers": lambda **_kw: {"name": "clips_and_covers", "ok": True, "detail": "cached"},
        },
    )
    fake_ansi_pytest = types.SimpleNamespace(returncode=0, stdout=noisy_ansi, stderr="")
    gate = qc_local.evaluate_quality_gate(env={}, repo_root=REPO_ROOT, run_fn=lambda *a, **kw: fake_ansi_pytest)
    rp = next(b for b in gate["breakdown"] if b["name"] == "root_pytest")
    assert rp["ok"] is False and "3 skipped" in rp["detail"]
    assert gate["standards_readiness"]["ok"] is True and gate["editorial_bidi_hygiene"]["ok"] is True


def test_git_log_clip_freshness_immune_to_equal_mtimes(tmp_path: Path):
    """Git-based clip_freshness uses commit history (git log -1 --format=%ct), immune to equal mtimes."""
    git_repo = tmp_path / "git_ep_repo"
    git_ep = git_repo / "videos" / "demo"
    (git_ep / "clips").mkdir(parents=True)
    (git_ep / "chapters").mkdir(parents=True)
    ihdr = struct.pack(">IIBBBBB", 1280, 720, 8, 2, 0, 0, 0)
    clip_p = git_ep / "clips" / "ch01_S01.png"
    clip_p.write_bytes(b"\x89PNG\r\n\x1a\n" + struct.pack(">I", 13) + b"IHDR" + ihdr + b"\x00\x00\x00\x00")
    shot_p = git_ep / "chapters" / "shots01_demo.py"
    shot_p.write_text("class S01: pass\n", encoding="utf-8")
    git_env = {
        **os.environ,
        "GIT_AUTHOR_NAME": "QC Test",
        "GIT_AUTHOR_EMAIL": "qc@example.test",
        "GIT_COMMITTER_NAME": "QC Test",
        "GIT_COMMITTER_EMAIL": "qc@example.test",
    }
    subprocess.run(["git", "init", "-q"], cwd=str(git_repo), check=True, timeout=15)
    subprocess.run(["git", "add", "."], cwd=str(git_repo), check=True, timeout=15)
    subprocess.run(
        ["git", "commit", "-q", "-m", "initial clip and shot"],
        cwd=str(git_repo),
        env={**git_env, "GIT_AUTHOR_DATE": "1700000000 +0000", "GIT_COMMITTER_DATE": "1700000000 +0000"},
        check=True,
        timeout=15,
    )
    fresh_ok = qc_local.check_clip_freshness(episode_dir=git_ep, repo_root=git_repo, strict=True)
    assert fresh_ok["ok"] is True and fresh_ok["source"] == "git_log"
    shot_p.write_text("class S01:\n    x = 1\n", encoding="utf-8")
    subprocess.run(["git", "add", "."], cwd=str(git_repo), check=True, timeout=15)
    subprocess.run(
        ["git", "commit", "-q", "-m", "update shot without re-rendering clip"],
        cwd=str(git_repo),
        env={**git_env, "GIT_AUTHOR_DATE": "1700003600 +0000", "GIT_COMMITTER_DATE": "1700003600 +0000"},
        check=True,
        timeout=15,
    )
    os.utime(clip_p, (1_700_005_000, 1_700_005_000))
    os.utime(shot_p, (1_700_005_000, 1_700_005_000))
    stale_git = qc_local.check_clip_freshness(episode_dir=git_ep, repo_root=git_repo, strict=True)
    assert stale_git["ok"] is False and stale_git["source"] == "git_log"
    assert any("git commit is newer than ch01_S01.png" in v for v in stale_git["violations"])


def test_security_ttml_dtd_and_gemini_tts_model_validation(tmp_path: Path):
    """validate_ttml_xml rejects DOCTYPE/ENTITY & synthesize_gemini_tts rejects injected model slugs."""
    from pipeline import audio_master

    # 1. validate_ttml_xml rejects XML DOCTYPE and ENTITY declarations before ET.fromstring
    for malicious_ttml in (
        '<?xml version="1.0"?><!DOCTYPE tt [<!ENTITY xxe SYSTEM "file:///etc/passwd">]><tt/>',
        '<!ENTITY boom "payload"><tt xmlns="http://www.w3.org/ns/ttml"/>',
    ):
        res = qc_local.validate_ttml_xml(malicious_ttml)
        assert res["ok"] is False
        assert any("security violation" in v.lower() and "doctype" in v.lower() for v in res["violations"])
    # 2. synthesize_gemini_tts rejects invalid/injected model identifiers before URL/network calls
    called = False

    def _never_called(*_a, **_kw):
        nonlocal called
        called = True
        return {}

    for bad_model in (
        "",
        "../v1/evil",
        "gemini-3.8-flash-tts?key=leak",
        "gemini@evil.example",
        "gemini 3.8",
        "models/gemini-3.8-flash-tts#frag",
    ):
        with pytest.raises(ValueError, match="Invalid Gemini TTS model"):
            audio_master.synthesize_gemini_tts(
                tmp_path / "out.wav", text="اختبار أمني", model=bad_model, transport=_never_called
            )
    assert called is False


def test_ast_guard_flags_tight_conduit_clearance_and_lint_ignore_bypass(
    tmp_path: Path, live_static_ast_audit, write_files
):
    """Static AST guard rejects tight DOWN conduit buff < 0.16 and _mark_lint_ignore conduits adjacent to text/pillars.
    """
    assert live_static_ast_audit["ok"] is True, f"Unexpected AST violations: {live_static_ast_audit['violations']}"
    cases = [
        (
            "ep_tight",
            "shots01_demo.py",
            "class S01Demo(ShotScene):\n    def construct(self):\n"
            "        p1 = _node_pillar('cpu-fill', 'الذكاء', 'البيانات', '#FFFFFF')\n"
            "        v_ln = Line(UP * 0.3, DOWN * 0.3)\n        v_ln.next_to(p1, DOWN, buff=0.06)\n",
            "tight vertical conduit/line clearance",
        ),
        (
            "ep_ign",
            "shots02_demo.py",
            "class S02Demo(ShotScene):\n    def construct(self):\n        col_mob = ar('المنصات')\n"
            "        v_ln = _mark_lint_ignore(Line(UP * 0.3, DOWN * 0.3))\n"
            "        v_ln.next_to(col_mob, DOWN, buff=0.24)\n",
            "lint-ignored foreground divider/conduit",
        ),
        (
            "ep_ok",
            "shots03_demo.py",
            "class S03Demo(ShotScene):\n    def construct(self):\n"
            "        p1 = _node_pillar('cpu-fill', 'الذكاء', 'البيانات', '#FFFFFF')\n"
            "        v_ln = Line(UP * 0.3, DOWN * 0.3)\n        v_ln.next_to(p1, DOWN, buff=0.24)\n",
            None,
        ),
    ]
    for ep_name, fname, src, expect_tok in cases:
        write_files({f"{ep_name}/chapters/{fname}": src})
        res = qc_local.audit_static_scene_and_rtl_ast(episode_dir=tmp_path / ep_name, repo_root=tmp_path)
        if expect_tok is None:
            assert res["ok"] is True, res["violations"]
        else:
            assert_audit_violations(res, expect_tok)


@pytest.mark.requires_manim
def test_lint_frame_foreground_line_over_arabic_text_and_strikethrough_guard():
    """lint_frame flags untagged or off-center foreground lines crossing Arabic text while allowing centered
    strike-throughs.
    """
    from manim import DOWN, LEFT, ORIGIN, RIGHT, Line
    from components.arabic import ar
    from components.sync import ShotScene

    def _run_lint_with_line(line_mob, *, txt_text="بلا نص منشور"):
        sc = ShotScene()
        sc.require_logo_lint = False
        sc.strict_lint = False
        sc.strict_structural_lint = False
        txt = ar(txt_text, size=42)
        sc.add(txt, line_mob)
        return sc.lint_frame(require_logo=False, check_contrast=False, strict=False)

    # 1. Untagged foreground scan line intersecting Arabic text -> flagged
    txt_ref = ar("بلا نص منشور", size=42)
    bad_scan = Line(txt_ref.get_left() + LEFT * 0.2, txt_ref.get_right() + RIGHT * 0.2, stroke_width=3.0)
    v_bad = _run_lint_with_line(bad_scan)
    assert any(v["kind"] == "text_element_collision" and v.get("element_type") == "Line" for v in v_bad)
    # 2. Tagged intentional_strikethrough centered on target Arabic text vertical midpoint -> allowed
    txt_strike = ar("والعلوم والتكنولوجيا", size=42)
    good_strike = Line(
        txt_strike.get_left() + LEFT * 0.1,
        txt_strike.get_right() + RIGHT * 0.1,
        stroke_width=5.0,
    ).next_to(txt_strike, ORIGIN, buff=0)
    good_strike.intentional_strikethrough = True
    v_good = _run_lint_with_line(good_strike, txt_text="والعلوم والتكنولوجيا")
    assert not any(v["kind"] == "text_element_collision" for v in v_good), v_good
    # 3. Tagged intentional_strikethrough off-center near descenders -> flagged
    off_center = Line(
        txt_strike.get_left() + LEFT * 0.1,
        txt_strike.get_right() + RIGHT * 0.1,
        stroke_width=5.0,
    ).shift(DOWN * (txt_strike.height * 0.45))
    off_center.intentional_strikethrough = True
    v_off = _run_lint_with_line(off_center, txt_text="والعلوم والتكنولوجيا")
    assert any(v["kind"] == "text_element_collision" and "off-center" in v["detail"] for v in v_off)
    # 4. Line placed cleanly clear of text -> allowed
    clear_line = Line(txt_ref.get_left(), txt_ref.get_right(), stroke_width=3.0).next_to(txt_ref, DOWN, buff=0.45)
    v_clear = _run_lint_with_line(clear_line)
    assert not any(v["kind"] == "text_element_collision" for v in v_clear), v_clear


def test_qc_editorial_guard_flags_latin_question_mark_adjacent_to_arabic():
    """_scan_editorial_and_bidi_text flags Latin '?' adjacent to Arabic copy while allowing '؟' and URLs."""
    # 1. Latin '???' adjacent to Arabic currency -> flagged
    v_redacted = qc_visual._scan_editorial_and_bidi_text("S53.py", "???  د.ع", line_no=10)
    assert any("Latin '?'" in v for v in v_redacted), v_redacted
    # 2. Trailing Latin '?' after Arabic question -> flagged
    v_trail = qc_visual._scan_editorial_and_bidi_text("S01.py", "هل هذا صحيح?", line_no=20)
    assert any("Latin '?'" in v for v in v_trail), v_trail
    # 3. Arabic question marks '؟' -> allowed
    v_ar = qc_visual._scan_editorial_and_bidi_text("S53.py", "؟؟؟  د.ع", line_no=10)
    assert not any("Latin '?'" in v for v in v_ar), v_ar
    # 4. URL query string with '?' alongside Arabic -> allowed
    v_url = qc_visual._scan_editorial_and_bidi_text(
        "S02.py", "المصدر https://example.com/doc?id=590&lang=ar", line_no=30
    )
    assert not any("Latin '?'" in v for v in v_url), v_url


@pytest.mark.requires_numpy
def test_shipped_portraits_audit_and_delivery_diversity_gate(live_portraits_audit, live_delivery_audit):
    """All 12 shipped portraits pass hardened audit_portraits() and live delivery diversity gate."""
    shipped = live_portraits_audit
    assert shipped["ok"] is True, shipped["violations"]
    assert shipped["status"] == "PASS" and shipped["checked_count"] == 12
    delivery = live_delivery_audit
    assert "shot_photo_diversity" in delivery["checks"]
    assert delivery["checks"]["shot_photo_diversity"]["ok"] is True
    assert delivery["checks"]["shot_photo_diversity"]["unique_photo_diversity_ratio"] >= 0.95
    assert delivery["checks"]["shot_photo_diversity"]["cross_chapter_reuse_count"] == 0


@pytest.mark.requires_pil
def test_audit_portraits_rejects_face_blur_seam_mirror_and_lapel_smudge(
    clean_synthetic_portrait, audit_single_portrait
):
    """audit_portraits() rejects face-ROI blur, top-15% seams, mirrored top padding, and lapel smudges."""
    from PIL import Image as pil_image, ImageDraw as pil_draw

    assert audit_single_portrait("clean", clean_synthetic_portrait)["ok"] is True
    blurry_im = clean_synthetic_portrait.copy()
    pil_draw.Draw(blurry_im).rectangle((50, 40, 206, 220), fill=(140, 120, 110))
    res_blur = audit_single_portrait("blurry_roi", blurry_im)
    assert res_blur["ok"] is False and any("face-ROI sharpness" in v for v in res_blur["violations"])
    seam_im = clean_synthetic_portrait.copy()
    draw_s = pil_draw.Draw(seam_im)
    draw_s.rectangle((0, 0, 255, 38), fill=(245, 245, 245))
    draw_s.rectangle((0, 39, 255, 45), fill=(30, 30, 30))
    res_seam = audit_single_portrait("top_seam", seam_im)
    assert res_seam["ok"] is False and any("top-15% horizontal seam" in v for v in res_seam["violations"])
    mir_im = clean_synthetic_portrait.copy()
    left_band = mir_im.crop((0, 0, 128, 36))
    mir_im.paste(left_band.transpose(pil_image.Transpose.FLIP_LEFT_RIGHT), (128, 0))
    res_mir = audit_single_portrait("mirrored_top", mir_im)
    assert res_mir["ok"] is False and any("mirrored padding seam" in v for v in res_mir["violations"])
    smudge_im = clean_synthetic_portrait.copy()
    sm_draw = pil_draw.Draw(smudge_im)
    for x in range(48, 64):
        c = 200 if x % 2 == 0 else 20
        sm_draw.line([(x, 250), (x, 383)], fill=(c, c, c))
    res_smudge = audit_single_portrait("lapel_smudge", smudge_im)
    assert res_smudge["ok"] is False and any("lower-torso/lapel vertical smudge" in v for v in res_smudge["violations"])


def test_per_clip_freshness_isolation_and_8k_manifest_floor(tmp_path: Path, write_files, write_json):
    """Per-clip/per-chapter freshness isolation and strict 8K manifest floor."""
    assert (
        (qc_local.MIN_MANIFEST_NATIVE_WIDTH, qc_local.MIN_MANIFEST_NATIVE_HEIGHT)
        == (media_selector.MIN_MANIFEST_NATIVE_WIDTH, media_selector.MIN_MANIFEST_NATIVE_HEIGHT)
        == (3840, 2160)
    )
    assert (
        (qc_local.STRICT_8K_NATIVE_WIDTH, qc_local.STRICT_8K_NATIVE_HEIGHT)
        == (media_selector.STRICT_8K_NATIVE_WIDTH, media_selector.STRICT_8K_NATIVE_HEIGHT)
        == (7680, 4320)
    )
    sub8k_manifest = write_json(
        tmp_path / "sub8k_manifest.json",
        [
            {
                "path": "ch01/four_k_only.jpg",
                "source_url": "https://upload.wikimedia.org/wikipedia/commons/a/a1/FourK.jpg",
                "source_width": 3840,
                "source_height": 2160,
                "width": 7680,
                "height": 4320,
                "is_4k": True,
                "is_8k": True,
                "screening_passed": True,
                "visual_verified": True,
            }
        ],
    )
    assert_audit_violations(
        qc_local.check_media_manifest_native_resolution(manifest_path=sub8k_manifest, repo_root=tmp_path), "7680x4320"
    )
    git_repo = tmp_path / "fresh_git_repo"
    git_ep = git_repo / "videos" / "demo"
    png_bytes = (
        b"\x89PNG\r\n\x1a\n"
        + struct.pack(">I", 13)
        + b"IHDR"
        + struct.pack(">IIBBBBB", 1280, 720, 8, 2, 0, 0, 0)
        + b"\x00\x00\x00\x00"
    )
    write_files(
        {
            **{
                f"videos/demo/clips/{c}": png_bytes
                for c in ("ch01_S01Alpha.png", "ch01_S02Beta.png", "ch02_S09Gamma.png")
            },
            "videos/demo/chapters/shots01_alpha.py": "class S01Alpha: pass\nclass S02Beta: pass\n",
            "videos/demo/chapters/shots02_gamma.py": "class S09Gamma: pass\n",
            "components/shot_helpers.py": "X = 1\n",
        },
        root=git_repo,
    )
    _git_commit_at(git_repo, 1700000000, "initial baseline", init=True)
    r0 = qc_local.check_clip_freshness(episode_dir=git_ep, repo_root=git_repo)
    assert r0["ok"] is True and r0["status"] == "PASS" and r0["stale_clips"] == []
    write_files(
        {
            "videos/demo/chapters/shots01_alpha.py": "class S01Alpha:\n    v = 2\nclass S02Beta:\n    v = 2\n",
            "videos/demo/chapters/shots02_gamma.py": "class S09Gamma:\n    v = 2\n",
        },
        root=git_repo,
    )
    _git_commit_at(git_repo, 1700003600, "edit ch01 and ch02")
    (git_ep / "clips" / "ch01_S01Alpha.png").write_bytes(png_bytes + b"\x01")
    _git_commit_at(git_repo, 1700007200, "re-render only ch01_S01Alpha")
    r1 = qc_local.check_clip_freshness(episode_dir=git_ep, repo_root=git_repo)
    assert r1["ok"] is False and r1["status"] == "FAIL" and "ch01_S01Alpha.png" not in r1["stale_clips"]
    assert {"ch01_S02Beta.png", "ch02_S09Gamma.png"}.issubset(r1["stale_clips"]) and {"S02Beta", "S09Gamma"}.issubset(
        r1["stale_shot_names"]
    )
    assert_audit_violations(
        qc_local.check_clips_and_covers(episode_dir=git_ep, repo_root=git_repo), "ch02_S09Gamma.png"
    )
    (git_repo / "components" / "shot_helpers.py").write_text("_CFG = {}\n_CFG['x'] = 2\n", encoding="utf-8")
    _git_commit_at(git_repo, 1700010800, "update shared component (complex top-level stmt fails closed)")
    r2 = qc_local.check_clip_freshness(episode_dir=git_ep, repo_root=git_repo)
    assert r2["ok"] is False and set(r2["stale_clips"]) == {
        "ch01_S01Alpha.png",
        "ch01_S02Beta.png",
        "ch02_S09Gamma.png",
    }


def test_visual_ast_percentage_inversion_clamp_and_safe_margin_guards(tmp_path: Path):
    """Visual & AST guards for %B-%A inversion, '% ؟', bar clamp max(0.08, ...), and 10% safe margins."""
    syn_ep = tmp_path / "guards_ep"
    (syn_ep / "chapters").mkdir(parents=True)
    (syn_ep / "chapters" / "shots01_guards.py").write_text(
        'class S01Bad(ShotScene):\n    INV = "هامش %20-%10 سنوياً"\n    Q = "نسبة % ؟ غير محددة"\n'
        "def _deduction_split_bar(fee_frac):\n    return max(0.08, min(1.0, float(fee_frac)))\n",
        encoding="utf-8",
    )
    ast_bad = qc_local.audit_static_scene_and_rtl_ast(episode_dir=syn_ep, repo_root=tmp_path)
    ast_joined = "\n".join(ast_bad["violations"])
    assert (
        ast_bad["ok"] is False
        and "inverted compound percentage range" in ast_joined
        and "% ؟" in ast_joined
        and "proportional bar minimum-clamp floor" in ast_joined
    )
    ed_bad = qc_local.audit_episode_editorial_and_bidi_hygiene(episode_dir=syn_ep, repo_root=tmp_path)
    ed_joined = "\n".join(ed_bad["violations"])
    assert ed_bad["ok"] is False and "inverted compound percentage range" in ed_joined and "% ؟" in ed_joined


@pytest.mark.requires_pil
def test_formal_portraits_qc_rejects_halo_chroma_framing_and_bad_metadata(
    tmp_path: Path, clean_synthetic_portrait, audit_single_portrait, live_portraits_audit, repo_ast_cache
):
    """Hardened audit_portraits() rejects cutout halos, neon chroma streaks, framing outliers, and bad metadata."""
    from PIL import Image as pil_image, ImageDraw as pil_draw

    meta_path = REPO_ROOT / "assets" / "people" / "portraits_metadata.json"
    assert (
        live_portraits_audit["ok"] is True
        and live_portraits_audit["checked_count"] == 12
        and meta_path.is_file()
        and len(repo_ast_cache.get_json(meta_path)["portraits"]) == 12
        and audit_single_portrait("clean_ok", clean_synthetic_portrait)["ok"] is True
    )

    def _fill_suit(draw):
        for y in range(240, 384, 6):
            for x in range(0, 256, 10):
                c = 35 + ((x + y * 3) % 30)
                draw.rectangle((x, y, x + 5, y + 3), fill=(c, c + 3, c + 8))

    halo_im = pil_image.new("RGB", (256, 384), (225, 225, 225))
    hd = pil_draw.Draw(halo_im)
    for box, fill in (
        ((50, 36, 206, 224), (35, 35, 35)),
        ((70, 56, 186, 204), (195, 155, 135)),
        ((96, 102, 118, 118), (25, 25, 25)),
        ((138, 102, 160, 118), (25, 25, 25)),
    ):
        hd.ellipse(box, fill=fill)
    for y in range(66, 190, 10):
        hd.line([(84, y), (172, y + 3)], fill=(120 + (y % 50), 90, 80), width=2)
    _fill_suit(hd)
    assert_audit_violations(audit_single_portrait("cutout_halo", halo_im), "cutout-halo")
    chroma_im = clean_synthetic_portrait.copy()
    cd = pil_draw.Draw(chroma_im)
    for x in range(0, 256, 16):
        cd.rectangle((x, 0, x + 7, 72), fill=(240, 20, 210) if (x // 16) % 2 == 0 else (15, 220, 245))
    assert_audit_violations(audit_single_portrait("chroma_streak", chroma_im), "chroma-streak")
    tiny_im = pil_image.new("RGB", (256, 384), (70, 75, 85))
    td = pil_draw.Draw(tiny_im)
    for x in range(0, 256, 8):
        shade = 60 + (x * 19) % 45
        td.line([(x, 0), (x + 12, 60)], fill=(shade, shade + 4, shade + 8), width=3)
    td.ellipse((112, 100, 144, 126), fill=(190, 150, 130))
    for y in range(56, 205, 8):
        td.line([(70, y), (186, y + 2)], fill=(50 + (y % 40), 55, 65), width=2)
    _fill_suit(td)
    assert_audit_violations(audit_single_portrait("tiny_head", tiny_im), "face-height framing")
    tmp_png = tmp_path / "meta_probe.png"
    clean_synthetic_portrait.save(tmp_png, "PNG")
    good_sha = hashlib.sha256(tmp_png.read_bytes()).hexdigest()
    assert (
        audit_single_portrait(
            "meta_ok",
            clean_synthetic_portrait,
            metadata={
                "schema_version": 1,
                "portraits": {
                    "meta_ok.png": {
                        "source_url": "https://example.org/official.jpg",
                        "pose": "composed_non_speaking",
                        "capture_type": "formal_headshot",
                        "sha256": good_sha,
                    }
                },
            },
        )["ok"]
        is True
    )
    assert_audit_violations(
        audit_single_portrait(
            "meta_bad",
            clean_synthetic_portrait,
            metadata={
                "schema_version": 1,
                "portraits": {
                    "meta_bad.png": {
                        "source_url": "https://example.org/tv.jpg",
                        "pose": "mid_speech",
                        "capture_type": "tv_broadcast_still",
                        "sha256": "0" * 64,
                    }
                },
            },
        ),
        "sha256 mismatch",
        "non-formal portrait capture_type",
        "non-composed portrait pose",
    )


@pytest.mark.requires_manim
def test_progress_bar_rtl_enforces_single_line_labels():
    """progress_bar_rtl raises LayoutOverflowError on wrapped labels and passes adequate widths."""
    from components.charts import progress_bar_rtl
    from components.layout import LayoutOverflowError

    with pytest.raises(LayoutOverflowError):
        progress_bar_rtl("الأنظمة الأساسية", 0.605, value_text="60.5", width=3.80, label_size=38)
    with pytest.raises(LayoutOverflowError):
        progress_bar_rtl("مقابل المليار", 0.84, value_text="840 مليون", width=3.60, label_size=38)
    assert progress_bar_rtl("الأنظمة الأساسية", 0.605, value_text="60.5", width=6.40, label_size=38) is not None
    assert progress_bar_rtl("مقابل المليار", 0.84, value_text="840 مليون", width=6.55, label_size=38) is not None


def test_episode_facts_caveats_ast_drift_detection(tmp_path: Path, live_episode_facts_audit):
    """AST caveat/drift checks pass live repo and fail on uncaveated synthetic chapter facts."""
    live_res = live_episode_facts_audit
    assert live_res["ok"] is True and live_res["violations"] == [] and live_res["checked_files"] >= 14
    syn_ep = tmp_path / "videos" / "syn-ep"
    ch_dir = syn_ep / "chapters"
    ch_dir.mkdir(parents=True)
    (ch_dir / "shots05_budget.py").write_text(
        "class S33NonOilTotal:\n    def construct(self):\n        return (11.5, 11500.0, '15 تريليون دينار')\n",
        encoding="utf-8",
    )
    (ch_dir / "shots07_boycott.py").write_text(
        "class S52Number950vs590:\n    def construct(self):\n"
        "        return (CITED_DECISION_AR, CABINET_DECISION_AR, 's52.published')\n"
        "class S52bStaff300to600:\n    def construct(self):\n        return RESEARCH_AUTHORITY_STAFF_AR\n",
        encoding="utf-8",
    )
    (ch_dir / "shots14_tests.py").write_text(
        "class S113DraftDeadline:\n    def construct(self):\n        return ('مهلة الثلاثة أشهر', '3 أشهر')\n",
        encoding="utf-8",
    )
    bad_res = qc_local.check_episode_facts_caveats(syn_ep, repo_root=tmp_path)
    assert bad_res["ok"] is False
    joined = "\n".join(bad_res["violations"])
    for req in (
        "NON_OIL_REVENUE_USD_BILLIONS",
        "NON_OIL_REVENUE_IQD_TRILLIONS",
        "s52.published",
        "MERGED_ENTITIES_CAVEAT_AR",
        "RESEARCH_AUTHORITY_STAFF_CAVEAT_AR",
        "DRAFT_LAW_DEADLINE_CAVEAT_AR",
    ):
        assert req in joined


def test_sources_tool_lint_rejects_discovery_domain_provenance_drift(live_sources_payloads, run_sources_lint):
    """sources_tool.cmd_lint rejects discovery_domain with verification_refs or mismatched citation status."""
    payload = live_sources_payloads.catalog_copy()
    disc = next(e for e in payload["sources"] if e.get("status") == "discovery_domain")
    disc["verification_refs"] = ["plan/verification-round36.md"]
    disc["citations"] = []
    ver = next(e for e in payload["sources"] if e.get("status") == "verified" and e.get("citations"))
    ver["citations"][0]["status"] = "discovery_domain"
    rc, out = run_sources_lint("discovery_provenance_drift", payload)
    assert rc == 1
    assert "discovery_domain carries verification_refs" in out
    assert "cannot carry status == 'discovery_domain'" in out


def test_metadata_seo_limits_and_youtube_paste_readiness(tmp_path: Path, repo_ast_cache):
    """Section 3 >5000 overflow, EN ellipsis, chapter drift, YouTube paste-readiness, and pinned comment parity."""
    ep_dir = REPO_ROOT / "videos" / "iraq-digital-govt"
    syn_meta_ep = tmp_path / "videos" / "iraq-digital-govt"
    (syn_meta_ep / "captions").mkdir(parents=True)
    for rel in (
        "metadata_seo.md",
        "sources_config.json",
        "engagement_kit.md",
        "captions/captions.ar.srt",
        "captions/captions.en.srt",
    ):
        shutil.copy2(ep_dir / rel, syn_meta_ep / rel)
    assert qc_delivery._audit_metadata_seo(syn_meta_ep, "videos/iraq-digital-govt", [])["ok"] is True
    orig_meta = (syn_meta_ep / "metadata_seo.md").read_text(encoding="utf-8")
    _ch3 = repo_ast_cache.get_json(ep_dir / "sources_config.json")["canonical_chapters"][2]
    ch3_ts = _ch3 if isinstance(_ch3, str) else _ch3[0]
    bloated_meta = "وزارة الاقتصاد الرقمي والحوكمة\n" + orig_meta.replace(
        "المصادر الموثّقة", ("\n- https://example.org/extra-source-padding-line\n" * 120) + "\nالمصادر الموثّقة", 1
    ).replace(f"\n{ch3_ts} ", "\n03:20 ", 1)
    (syn_meta_ep / "metadata_seo.md").write_text(bloated_meta, encoding="utf-8")
    (syn_meta_ep / "captions" / "captions.en.srt").write_text(
        (syn_meta_ep / "captions" / "captions.en.srt")
        .read_text(encoding="utf-8")
        .replace("today's test.", "today's test…", 1),
        encoding="utf-8",
    )
    assert_audit_violations(
        qc_delivery._audit_metadata_seo(syn_meta_ep, "videos/iraq-digital-govt", []),
        "5000",
        "وزارة الاقتصاد الرقمي والحوكمة",
        "ellipsis",
        "drifts from captions.ar.srt",
    )
    reg_meta = (
        orig_meta.replace("\n00:00 المقدمة", "\n- `00:00` المقدمة", 1)
        .replace("https://stripe.com/global", "`https://stripe.com/global`", 1)
        .replace("\nالفصول الزمنية (Chapters)", "\n### الفصول الزمنية (Chapters)", 1)
        .replace("*أبرز الجهات", "**أبرز الجهات", 1)
        .replace("في الحلقة:*", "في الحلقة:**", 1)
        .replace("معاملتك وفلوسك", "> معاملتك وفلوسك", 1)
        .replace("#الفرقدي_العراقي", "", 1)
    )
    (syn_meta_ep / "metadata_seo.md").write_text(reg_meta, encoding="utf-8")
    assert_audit_violations(
        qc_delivery._audit_metadata_seo(syn_meta_ep, "videos/iraq-digital-govt", []),
        "backticked timestamp",
        "legacy bulleted chapter",
        "backticked URL",
        "raw Markdown heading",
        "**bold**",
        "blockquote",
        "missing required YouTube hashtag",
    )
    (syn_meta_ep / "metadata_seo.md").write_text(orig_meta, encoding="utf-8")
    (syn_meta_ep / "captions" / "captions.en.srt").write_text(
        repo_ast_cache.get_text(ep_dir / "captions" / "captions.en.srt"), encoding="utf-8"
    )
    (syn_meta_ep / "engagement_kit.md").write_text(
        repo_ast_cache.get_text(ep_dir / "engagement_kit.md").replace(
            "https://almasalah.com/archives/145291", "`https://almasalah.com/archives/145291`", 1
        ),
        encoding="utf-8",
    )
    assert_audit_violations(
        qc_delivery._audit_metadata_seo(syn_meta_ep, "videos/iraq-digital-govt", []),
        "backticked URL",
        "does not match metadata_seo.md Section 4",
    )


def test_editorial_brand_transliteration_and_per_clip_mtime_freshness(tmp_path: Path):
    """Editorial brand transliteration hygiene and per-clip mtime freshness isolation."""
    ed_ep = tmp_path / "videos" / "ed_demo"
    (ed_ep / "chapters").mkdir(parents=True)
    (ed_ep / "engagement_kit.md").write_text(
        "سترايب وباي بال وسوبر كي ووكوميرس وPayPal و SuperQi، — future is on the line\n", encoding="utf-8"
    )
    bad_ed = qc_local.audit_episode_editorial_and_bidi_hygiene(episode_dir=ed_ep, repo_root=tmp_path)
    bad_ed_str = "\n".join(bad_ed["violations"])
    assert (
        bad_ed["ok"] is False
        and ("brand transliteration" in bad_ed_str.lower() or "سترايب" in bad_ed_str)
        and "WooCommerce" in bad_ed_str
        and "joined" in bad_ed_str.lower()
        and ("doom" in bad_ed_str.lower() or "on the line" in bad_ed_str.lower())
    )
    fresh_root = tmp_path / "fresh_repo"
    fresh_ep = fresh_root / "videos" / "demo"
    (fresh_ep / "chapters").mkdir(parents=True)
    (fresh_ep / "clips").mkdir(parents=True)
    (fresh_root / "components").mkdir(parents=True)
    ch1_py, ch2_py = fresh_ep / "chapters" / "shots01_a.py", fresh_ep / "chapters" / "shots02_b.py"
    ch1_py.write_text("class S01Fresh(Scene):\n    pass\n", encoding="utf-8")
    ch2_py.write_text("class S02Stale(Scene):\n    pass\n", encoding="utf-8")
    clip1, clip2 = fresh_ep / "clips" / "ch01_S01Fresh.png", fresh_ep / "clips" / "ch02_S02Stale.png"
    clip1.write_bytes(b"PNG1")
    clip2.write_bytes(b"PNG2")
    os.utime(ch1_py, (1000, 1000))
    os.utime(clip1, (2000, 2000))
    os.utime(ch2_py, (1500, 1500))
    os.utime(clip2, (1000, 1000))
    fr_res = qc_local.check_clip_freshness(episode_dir=fresh_ep, repo_root=fresh_root, strict=True, mtime_slack_s=60.0)
    assert fr_res["ok"] is False and fr_res["stale_shots"] == ["ch02_S02Stale.png"]


def test_chapter_scoped_driver_word_cues_order_and_drift(tmp_path: Path):
    """Chapter-scoped _audit_driver_word_cues passes live repo and rejects wrong-chapter/inverted cues."""
    ep_dir = REPO_ROOT / "videos" / "iraq-digital-govt"
    live_cues = qc_delivery._audit_driver_word_cues(ep_dir, "videos/iraq-digital-govt")
    assert live_cues["ok"] is True and live_cues["checked_anchors"] >= 405
    cue_ep = tmp_path / "videos" / "cue_demo"
    (cue_ep / "chapters").mkdir(parents=True)
    (cue_ep / "script.txt").write_text(
        "الجملة الأولى تبدأ هنا ثم الثانية بعدها.\nالفصل الثاني يتحدث عن موضوع مختلف تماماً.\n", encoding="utf-8"
    )
    (cue_ep / "script_segments.json").write_text(
        json.dumps(
            {
                "segments": [
                    {"segment_id": "seg_0001", "chapter": 1, "ar": "الجملة الأولى تبدأ هنا ثم الثانية بعدها."},
                    {"segment_id": "seg_0002", "chapter": 2, "ar": "الفصل الثاني يتحدث عن موضوع مختلف تماماً."},
                ]
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    (cue_ep / "chapters" / "drivers.py").write_text(
        'CH01_WORD_CUES = [\n    ("c1", "الجملة الأولى", 0.0),\n    ("c2", "ثم الثانية", 4.0),\n]\n', encoding="utf-8"
    )
    assert qc_delivery._audit_driver_word_cues(cue_ep, "videos/cue_demo")["ok"] is True
    (cue_ep / "chapters" / "drivers.py").write_text(
        'CH01_WORD_CUES = [\n    ("c1", "ثم الثانية", 4.0),\n    ("c2", "الجملة الأولى", 5.0),\n'
        '    ("c3", "موضوع مختلف", 6.0),\n]\n',
        encoding="utf-8",
    )
    bad_cues = qc_delivery._audit_driver_word_cues(cue_ep, "videos/cue_demo")
    bad_cues_str = "\n".join(bad_cues["violations"])
    assert bad_cues["ok"] is False and ("c1" in bad_cues_str or "c2" in bad_cues_str) and "c3" in bad_cues_str


def test_driver_word_cues_semantic_contiguity_order_and_filler_caps(tmp_path: Path, write_files, write_json):
    """_audit_driver_word_cues enforces shot-prefix contiguity, SHOTS order parity, filler caps, and token spans."""
    cue_ep = tmp_path / "videos" / "sem_demo"
    text = " ".join(f"كلمة{i}" for i in range(160))
    write_files({"script.txt": text + "\n"}, root=cue_ep)
    write_json(cue_ep / "script_segments.json", {"segments": [{"segment_id": "seg_0001", "chapter": 1, "ar": text}]})
    cases = [
        (
            'CH01_WORD_CUES = [("s01.plate", "كلمة0", 0.0), ("s01.out", "كلمة10", 2.0), ("s02.plate", "كلمة20", 4.0), '
            '("s02.out", "كلمة30", 6.0)]\nclass Chapter01:\n    SHOTS = (_s01.S01Hook, _s01.S02NoLaw)\n',
            True,
            None,
        ),
        (
            'CH01_WORD_CUES = [("s01.plate", "كلمة0", 0.0), ("s04.unit", "كلمة5", 1.0), ("s01.out", "كلمة10", 2.0), '
            '("s04.out", "كلمة20", 4.0)]\nclass Chapter01:\n    SHOTS = (_s01.S01Hook, _s01.S04SecondAfterOil)\n',
            False,
            "interleaved",
        ),
        (
            'CH01_WORD_CUES = [("s02.plate", "كلمة0", 0.0), ("s01.plate", "كلمة10", 2.0)]\nclass Chapter01:\n'
            '    SHOTS = (_s01.S01Hook, _s01.S02NoLaw)\n',
            False,
            "does not match",
        ),
        (
            'CH01_WORD_CUES = [("s01.lead1", "كلمة0", 0.0), ("s01.lead2", "كلمة2", 0.5), ("s01.lead3", "كلمة4", 1.0), '
            '("s01.lead4", "كلمة6", 1.5), ("s01.lead5", "كلمة8", 2.0), ("s01.out", "كلمة10", 2.5)]\nclass Chapter01:\n'
            '    SHOTS = (_s01.S01Hook,)\n',
            False,
            "filler",
        ),
        (
            'CH01_WORD_CUES = [("s01.plate", "كلمة0", 0.0), ("s01.out", "كلمة140", 30.0)]\nclass Chapter01:\n'
            '    SHOTS = (_s01.S01Hook,)\n',
            False,
            "token cap",
        ),
    ]
    for src, expect_ok, expect_tok in cases:
        write_files({"chapters/drivers.py": src}, root=cue_ep)
        res = qc_delivery._audit_driver_word_cues(cue_ep, "videos/sem_demo")
        assert res["ok"] is expect_ok and (
            not res["violations"] if expect_tok is None else any(expect_tok in v for v in res["violations"])
        )


@pytest.mark.parametrize(("alias", "canonical_name"), [("youtube", "youtube-8k60"), ("facebook", "facebook-1080p60")])
def test_unified_export_profiles_registry(alias: str, canonical_name: str):
    """Unified export profile registry in common.py stays in sync with audio_master, qc_core, and publish profiles."""
    from pipeline import audio_master, common, localization_and_publish as lap, qc_core

    canon = common.CANONICAL_EXPORT_PROFILES[canonical_name]
    assert canon["color_standard"] == "ITU-R BT.709" and canon["pix_fmt"] == "yuv420p"
    assert audio_master.EXPORT_PROFILES[canonical_name]["qc_max_bitrate_mbps"] == canon["qc_max_bitrate_mbps"]
    assert qc_core.EXPORT_PROFILES_QC[canonical_name]["max_bitrate_mbps"] == canon["qc_max_bitrate_mbps"]
    assert (lap.PRE_UPLOAD_PROFILES[canonical_name]["width"], lap.PRE_UPLOAD_PROFILES[canonical_name]["height"]) == (
        canon["width"],
        canon["height"],
    )
    assert common.resolve_export_profile_name(alias) == canonical_name
    assert "youtube-8k60-sdr" not in common.CANONICAL_EXPORT_PROFILES
    assert qc_core.EXPORT_PROFILES_QC["youtube-8k60"]["max_bitrate_mbps"] == 132.0


def test_unified_export_profiles_and_sdr_vmaf_xpsnr_runners(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, make_fake_subprocess_run
):
    """Active SDR VMAF & XPSNR runners build expected filtergraphs and honor phone-model constraints."""
    assert not hasattr(qc_local, "HDR_VMAF_4K_MODEL") and not hasattr(qc_local, "HDR_VMAF_MOBILE_MODEL")
    assert (qc_local.SDR_VMAF_HD_MODEL, qc_local.SDR_VMAF_4K_MODEL, qc_local.SDR_VMAF_PHONE_MODEL) == (
        "vmaf_v0.6.1neg",
        "vmaf_4k_v0.6.1",
        "vmaf_v0.6.1",
    )
    dist_sdr, ref_sdr = tmp_path / "dist_sdr.mp4", tmp_path / "ref_sdr.mp4"
    dist_sdr.write_bytes(b"sdr")
    ref_sdr.write_bytes(b"ref")
    monkeypatch.setattr(qc_local, "ffmpeg_supports_libvmaf", lambda **_kw: True)
    vmaf_cmds: list[list[str]] = []

    def _write_vmaf_log(argv, **_kw):
        log_tok = next(p for p in argv[argv.index("-lavfi") + 1].split(":") if p.startswith("log_path="))
        Path(log_tok.split("=", 1)[1].replace("\\:", ":")).write_text(
            json.dumps({"pooled_metrics": {"vmaf": {"mean": 96.42}}}), encoding="utf-8"
        )

    monkeypatch.setattr(
        qc_local, "_common_run_subprocess", make_fake_subprocess_run(record_cmds=vmaf_cmds, on_call=_write_vmaf_log)
    )
    sdr_ok = qc_local.measure_video_vmaf(dist_sdr, ref_sdr)
    assert (
        sdr_ok["skipped"] is False
        and sdr_ok["ok"] is True
        and sdr_ok["score"] == 96.42
        and sdr_ok["models"] == ["vmaf_v0.6.1neg"]
        and len(vmaf_cmds) == 1
    )
    assert vmaf_cmds[0][vmaf_cmds[0].index("-lavfi") + 1].startswith(
        "[0:v]settb=AVTB,setpts=PTS-STARTPTS,format=yuv420p[dist0];"
        "[1:v]settb=AVTB,setpts=PTS-STARTPTS,format=yuv420p[ref0];"
        "[dist0][ref0]scale2ref=flags=bicubic[dist][ref];"
        "[dist][ref]libvmaf=model=version=vmaf_v0.6.1neg:log_fmt=json:"
    )
    for bad_model in ("sdr_4k", "vmaf_4k_v0.6.1"):
        with pytest.raises(ValueError, match="phone"):
            qc_local.measure_video_vmaf(dist_sdr, ref_sdr, model=bad_model, phone_model=True)
    sdr_phone = qc_local.measure_video_vmaf(dist_sdr, ref_sdr, model="auto", width=3840, height=2160, phone_model=True)
    assert sdr_phone["models"] == ["vmaf_v0.6.1"] and sdr_phone["phone_model"] is True
    lavfi_1 = vmaf_cmds[1][vmaf_cmds[1].index("-lavfi") + 1]
    assert "|enable_transform=true" not in lavfi_1 and lavfi_1.startswith(
        "[0:v]settb=AVTB,setpts=PTS-STARTPTS,format=yuv420p[dist0];"
        "[1:v]settb=AVTB,setpts=PTS-STARTPTS,format=yuv420p[ref0];"
        "[dist0][ref0]scale2ref=flags=bicubic[dist][ref];"
        "[dist][ref]libvmaf=model='version=vmaf_v0.6.1\\:enable_transform=true':log_fmt=json:"
    )
    qc_local.measure_video_vmaf(dist_sdr, ref_sdr, model=str(tmp_path / "custom's_vmaf.json"), phone_model=True)
    lavfi_2 = vmaf_cmds[2][vmaf_cmds[2].index("-lavfi") + 1]
    assert (
        "|enable_transform=true" not in lavfi_2
        and "[dist][ref]libvmaf=model='path=" in lavfi_2
        and "\\:enable_transform=true':log_fmt=json:" in lavfi_2
        and "custom'\\''s_vmaf.json" in lavfi_2
    )
    assert qc_local.parse_args(["--vmaf-phone-model"]).vmaf_phone_model is True
    monkeypatch.setattr(qc_local, "ffmpeg_supports_xpsnr", lambda **_kw: True)
    xpsnr_cmds: list[list[str]] = []
    monkeypatch.setattr(
        qc_local,
        "_common_run_subprocess",
        make_fake_subprocess_run(
            stderr="XPSNR  y: 44.12  u: 46.50  v: 47.00  (minimum: 44.12)\n", record_cmds=xpsnr_cmds
        ),
    )
    xpsnr_ok = qc_local.measure_video_xpsnr(dist_sdr, ref_sdr)
    assert (
        xpsnr_ok["available"] is True
        and xpsnr_ok["skipped"] is False
        and xpsnr_ok["ok"] is True
        and xpsnr_ok["score"] == 44.12
    )
    assert [xpsnr_cmds[0][i + 1] for i, tok in enumerate(xpsnr_cmds[0]) if tok == "-i"] == [str(ref_sdr), str(dist_sdr)]
    assert xpsnr_cmds[0][xpsnr_cmds[0].index("-lavfi") + 1] == (
        "[1:v]settb=AVTB,setpts=PTS-STARTPTS,format=yuv420p[dist0];"
        "[0:v]settb=AVTB,setpts=PTS-STARTPTS,format=yuv420p[ref0];"
        "[dist0][ref0]scale2ref=flags=bicubic[dist][ref];"
        "[ref][dist]xpsnr"
    )
    monkeypatch.setattr(qc_local, "ffmpeg_supports_xpsnr", lambda **_kw: False)
    assert qc_local.measure_video_xpsnr(dist_sdr, ref_sdr)["skipped"] is True


def test_mp4_colr_nclx_and_ebu_lra_quality_gates(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, make_ffprobe_payload, make_mp4_box
):
    """Verify MP4 colr/nclx inspection and EBU Tech 3342 LRA bound in measure_loudness and export QC."""

    def _mk_mp4_with_colr(colr_payload: bytes | None) -> bytes:
        v_children = make_mp4_box(b"colr", colr_payload) if colr_payload is not None else b""
        stsd = make_mp4_box(
            b"stsd", struct.pack(">4sI", b"\x00\x00\x00\x00", 1) + make_mp4_box(b"hvc1", b"\x00" * 78 + v_children)
        )
        mdia = make_mp4_box(
            b"mdia",
            make_mp4_box(b"hdlr", b"\x00" * 8 + b"vide" + b"\x00" * 12)
            + make_mp4_box(b"minf", make_mp4_box(b"stbl", stsd)),
        )
        return (
            make_mp4_box(b"ftyp")
            + make_mp4_box(b"moov", make_mp4_box(b"trak", mdia))
            + make_mp4_box(b"mdat", b"\x00" * 32)
        )

    ok_mp4_info = qc_core.inspect_mp4_stream(io.BytesIO(_mk_mp4_with_colr(b"nclx" + struct.pack(">HHHB", 1, 1, 1, 0))))
    assert ok_mp4_info["fast_start"] is True and ok_mp4_info["colr_bt709_limited"] is True
    assert ok_mp4_info["colr"] == {
        "colour_type": "nclx",
        "colour_primaries": 1,
        "transfer_characteristics": 1,
        "matrix_coefficients": 1,
        "full_range_flag": 0,
    }
    no_colr_info = qc_core.inspect_mp4_stream(io.BytesIO(_mk_mp4_with_colr(None)))
    assert no_colr_info["colr"] is None and no_colr_info["colr_bt709_limited"] is False
    full_range_info = qc_core.inspect_mp4_stream(
        io.BytesIO(_mk_mp4_with_colr(b"nclx" + struct.pack(">HHHB", 1, 1, 1, 0x80)))
    )
    assert full_range_info["colr"]["full_range_flag"] == 1 and full_range_info["colr_bt709_limited"] is False
    assert (
        qc_core.inspect_mp4_stream(io.BytesIO(_mk_mp4_with_colr(b"nclx" + struct.pack(">HHHB", 9, 16, 9, 0))))[
            "colr_bt709_limited"
        ]
        is False
    )
    nclc_info = qc_core.inspect_mp4_stream(io.BytesIO(_mk_mp4_with_colr(b"nclc" + struct.pack(">HHH", 1, 1, 1))))
    assert nclc_info["colr"]["colour_type"] == "nclc" and nclc_info["colr_bt709_limited"] is False
    probe_ok = make_ffprobe_payload(7680, 4320, 186, 80_000_000, hevc=True)
    assert (
        qc_core.evaluate_export_encoding(probe_ok, profile="youtube-8k60", mp4_info=ok_mp4_info)[1]["checks"][
            "container_colr_bt709"
        ]["ok"]
        is True
    )
    bad_colr_rep = qc_core.evaluate_export_encoding(probe_ok, profile="youtube-8k60", mp4_info=no_colr_info)[1]
    assert bad_colr_rep["ok"] is False and bad_colr_rep["checks"]["container_colr_bt709"]["ok"] is False
    sample_wav = tmp_path / "speech.wav"
    sample_wav.write_bytes(b"RIFF")
    ebur_ok = (
        "Summary:\n  Integrated loudness:\n    I:         -14.0 LUFS\n  Loudness range:\n    LRA:         8.5 LU\n"
        "  True peak:\n    Peak:       -1.5 dBFS\n"
    )
    ebur_hi = (
        "Summary:\n  Integrated loudness:\n    I:         -14.0 LUFS\n  Loudness range:\n    LRA:        14.2 LU\n"
        "  True peak:\n    Peak:       -1.5 dBFS\n"
    )
    monkeypatch.setattr(
        qc_core, "run_subprocess", lambda *_a, **_kw: types.SimpleNamespace(returncode=0, stdout="", stderr=ebur_ok)
    )
    loud_ok = qc_core.measure_loudness(sample_wav)
    assert loud_ok["within_lra"] is True and loud_ok["within_target"] is True
    monkeypatch.setattr(
        qc_core, "run_subprocess", lambda *_a, **_kw: types.SimpleNamespace(returncode=0, stdout="", stderr=ebur_hi)
    )
    loud_hi = qc_core.measure_loudness(sample_wav)
    assert loud_hi["within_lra"] is False and loud_hi["within_target"] is False
    assert (
        qc_core.evaluate_export_encoding(
            probe_ok, profile="youtube-8k60", loudness_info={"lufs": -14.0, "true_peak": -1.5, "lra": 8.5}
        )[1]["checks"]["audio_loudness"]["ok"]
        is True
    )
    lra_fail_rep = qc_core.evaluate_export_encoding(
        probe_ok, profile="youtube-8k60", loudness_info={"lufs": -14.0, "true_peak": -1.5, "lra": 14.2}
    )[1]
    assert lra_fail_rep["ok"] is False and lra_fail_rep["checks"]["audio_loudness"]["ok"] is False


def test_quality_gate_c2pa_and_ssimulacra2_scoring(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, patch_attrs):
    """Verify QUALITY_WEIGHTS and evaluate_quality_gate scoring on C2PA and SSIMULACRA2 pass/fail paths."""
    assert {"c2pa_provenance", "camera_and_hud_contracts"} <= set(qc_local.QUALITY_WEIGHTS) and sum(
        qc_local.QUALITY_WEIGHTS.values()
    ) == 100
    patch_attrs(
        qc_local,
        {
            "check_wcag_contrast": lambda: {"name": "wcag_contrast", "ok": True, "detail": "ok"},
            "check_camera_and_hud_contracts": lambda **_kw: {
                "name": "camera_and_hud_contracts",
                "ok": True,
                "violations": [],
                "detail": "ok",
            },
            "check_retention_pacing": lambda **_kw: {"name": "retention_pacing", "ok": True, "detail": "ok"},
            "check_episode_contract": lambda **_kw: {"name": "episode_contract", "ok": True, "detail": "ok"},
            "check_core_and_smoke": lambda **_kw: {"name": "core_and_smoke", "ok": True, "detail": "ok"},
            "check_clips_and_covers": lambda **_kw: {"name": "clips_and_covers", "ok": True, "detail": "ok"},
            "check_standards_readiness": lambda **_kw: {"ok": True, "violations": []},
            "audit_episode_editorial_and_bidi_hygiene": lambda **_kw: {"ok": True, "violations": []},
            "check_channel_branding": lambda **_kw: {"ok": True, "violations": []},
            "discover_root_test_suites": lambda _r: ["tests/test_dummy.py"],
            "discover_pytest_command": lambda: ["pytest"],
        },
    )
    ok_run = lambda *_a, **_kw: types.SimpleNamespace(returncode=0, stdout="1 passed in 0.1s\n", stderr="")
    ok_c2pa = {"ok": True, "policy": "forbid", "files_checked": 4, "flagged": [], "pure_python_scan": True}
    skip_ssim = {"available": False, "skipped": True, "ok": True, "pairs_checked": 0, "results": []}
    monkeypatch.setattr(qc_local, "_audit_c2pa_and_ssimulacra2_gates", lambda *_a, **_kw: (ok_c2pa, skip_ssim))
    rep_clean = qc_local.evaluate_quality_gate(env={}, episode_dir=tmp_path, repo_root=tmp_path, run_fn=ok_run)
    assert rep_clean["passed"] is True and rep_clean["score"] == 100
    monkeypatch.setattr(
        qc_local,
        "_audit_c2pa_and_ssimulacra2_gates",
        lambda *_a, **_kw: ({**ok_c2pa, "ok": False, "flagged": ["youtube_4k.png has C2PA"]}, skip_ssim),
    )
    rep_c2pa_fail = qc_local.evaluate_quality_gate(env={}, episode_dir=tmp_path, repo_root=tmp_path, run_fn=ok_run)
    c2pa_entry = next(b for b in rep_c2pa_fail["breakdown"] if b["name"] == "c2pa_provenance")
    assert (
        rep_c2pa_fail["passed"] is False
        and rep_c2pa_fail["score"] < 100
        and c2pa_entry["ok"] is False
        and c2pa_entry["points"] == 0
    )
    bad_ssim = {
        "available": True,
        "skipped": False,
        "ok": False,
        "pairs_checked": 1,
        "results": [{"clip": "ch01_S01.png", "skipped": False, "ok": False, "score": 62.5}],
    }
    monkeypatch.setattr(qc_local, "_audit_c2pa_and_ssimulacra2_gates", lambda *_a, **_kw: (ok_c2pa, bad_ssim))
    rep_ssim_fail = qc_local.evaluate_quality_gate(env={}, episode_dir=tmp_path, repo_root=tmp_path, run_fn=ok_run)
    cc_entry = next(b for b in rep_ssim_fail["breakdown"] if b["name"] == "clips_and_covers")
    assert (
        rep_ssim_fail["passed"] is False
        and rep_ssim_fail["score"] < 100
        and cc_entry["ok"] is False
        and "SSIMULACRA2" in cc_entry["detail"]
        and rep_ssim_fail["ssimulacra2_audit"]["ok"] is False
    )


def test_ssimulacra2_runner_and_pure_python_c2pa_jumbf_policies(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    """Active SSIMULACRA2 runner and pure-Python C2PA JUMBF forbid/audit/require policies."""
    img_a, img_b = tmp_path / "ref.png", tmp_path / "dist.png"
    img_a.write_bytes(b"\x89PNG\r\n\x1a\n" + b"\x00" * 16)
    img_b.write_bytes(b"\x89PNG\r\n\x1a\n" + b"\x00" * 16)
    monkeypatch.setattr(qc_local, "ssimulacra2_available", lambda **_kw: "/usr/bin/ssimulacra2")
    monkeypatch.setattr(
        qc_local,
        "_common_run_subprocess",
        lambda argv, **_kw: types.SimpleNamespace(returncode=0, stdout="87.65\n", stderr=""),
    )
    s2_ok = qc_local.measure_image_ssimulacra2(img_b, img_a)
    assert s2_ok["available"] is True and s2_ok["skipped"] is False and s2_ok["ok"] is True and s2_ok["score"] == 87.65
    monkeypatch.setattr(qc_local, "ssimulacra2_available", lambda **_kw: None)
    assert qc_local.measure_image_ssimulacra2(img_b, img_a)["skipped"] is True
    monkeypatch.setattr(qc_local.shutil, "which", lambda *_a, **_kw: None)
    clean_png, c2pa_png = tmp_path / "clean_no_c2pa.png", tmp_path / "signed_c2pa.png"
    clean_png.write_bytes(b"\x89PNG\r\n\x1a\n" + struct.pack(">I", 0) + b"IEND" + struct.pack(">I", 0))
    cabx = b"c2pa.claim"
    c2pa_png.write_bytes(
        b"\x89PNG\r\n\x1a\n"
        + struct.pack(">I", len(cabx))
        + b"caBX"
        + cabx
        + struct.pack(">I", 0)
        + struct.pack(">I", 0)
        + b"IEND"
        + struct.pack(">I", 0)
    )
    from pipeline import localization_and_publish as lp, qc_core

    assert qc_core.VALID_C2PA_POLICIES == ("forbid", "audit", "require")
    assert qc_local.VALID_C2PA_POLICIES is qc_core.VALID_C2PA_POLICIES
    assert lp.VALID_C2PA_POLICIES is qc_core.VALID_C2PA_POLICIES
    assert qc_local.inspect_c2pa_provenance_readiness(clean_png, policy="forbid")["ok"] is True
    assert qc_local.inspect_c2pa_provenance_readiness(c2pa_png, policy="forbid")["ok"] is False
    audit_res = qc_local.inspect_c2pa_provenance_readiness(c2pa_png, policy="audit")
    assert audit_res["ok"] is True and audit_res["manifest_present"] is True
    assert qc_local.inspect_c2pa_provenance_readiness(c2pa_png, policy="require")["ok"] is True
    assert qc_local.inspect_c2pa_provenance_readiness(clean_png, policy="require")["ok"] is False
    with pytest.raises(ValueError, match="Unsupported C2PA policy"):
        qc_local.inspect_c2pa_provenance_readiness(clean_png, policy="allow")


# ---------------------------------------------------------------------------
# Channel Branding Assets, Safe Zones, Contrast, SVG Hygiene & sRGB PNG QC
# ---------------------------------------------------------------------------


def test_channel_branding_svg_hygiene_and_banner_copy(live_channel_branding_audit, repo_ast_cache):
    """Verify channel brand SVG hygiene, palette discipline, safe zones, and banner editorial copy."""
    assert live_channel_branding_audit["ok"] is True, (
        f"Channel branding QC failed: {live_channel_branding_audit['violations']}"
    )
    report = live_channel_branding_audit["report"]
    for svg_name in brand_assets.BRAND_SVG_FILES:
        hyg = report["hygiene"][svg_name]
        assert hyg["ok"] is True and hyg["unused_defs"] == [] and hyg["live_text_count"] == 0
        svg_raw = repo_ast_cache.get_text(REPO_ROOT / "assets" / "brand" / svg_name).lower()
        assert "#4da6ff" not in svg_raw
        assert all(ob.lower() not in svg_raw for ob in brand_assets.BRAND_FORBIDDEN_OFF_PALETTE_HEX)
    for plat in ("youtube", "facebook"):
        assert report["safe_zones"][plat]["ok"] is True
        leg = report["safe_zones"][plat]["mobile_legibility_360px"]
        assert leg["heroTitleText"] >= 12.0 and "taglineText" not in leg and leg["editorialPillarsText"] >= 12.0
    for bname in ("banner_youtube.svg", "banner_facebook.svg"):
        b_raw = repo_ast_cache.get_text(REPO_ROOT / "assets" / "brand" / bname)
        assert (
            brand_assets.BRAND_PILLARS_LABEL_AR in b_raw and "taglineText" not in b_raw and 'class="pillarDot"' in b_raw
        )
        assert (
            brand_assets.BRAND_LEGACY_TAGLINE_AR not in b_raw
            and brand_assets.BRAND_LEGACY_SCHEDULE_TEXT_AR not in b_raw
        )
        assert all(t not in b_raw for t in brand_assets.BRAND_FORBIDDEN_BANNER_TOPICS_AR)
        forbidden = (
            "linearGradient",
            "radialGradient",
            "ziggurat",
            "goldBannerGlow",
            "metopeFrames",
            "heroTitleExtrusion",
        )
        assert all(f.lower() not in b_raw.lower() for f in forbidden)
    assert "scale(0.640625)" not in repo_ast_cache.get_text(REPO_ROOT / "assets" / "brand" / "banner_facebook.svg")


def test_channel_branding_logo_svg_elements_and_palette(repo_ast_cache):
    """Verify logo_final.svg and logo_nobg.svg structure, masks, and canonical palette tokens."""
    final_raw = repo_ast_cache.get_text(REPO_ROOT / "assets" / "brand" / "logo_final.svg")
    assert 'id="fivePointStarOuter"' in final_raw and 'id="satelliteStar"' in final_raw
    assert 'id="fivePointStarInner"' not in final_raw and 'id="polarBeaconStar"' not in final_raw
    for col in (
        brand_assets.BRAND_COLOR_STAR_BLUE,
        brand_assets.BRAND_COLOR_STAR_STROKE,
        brand_assets.BRAND_COLOR_ORBIT_RING,
    ):
        assert col.upper() in final_raw.upper()
    assert brand_assets.BRAND_COLOR_SATELLITE_GLINT == brand_assets.BRAND_COLOR_STAR_BLUE == "#0000FF"
    assert (
        brand_assets.BRAND_COLOR_STAR_STROKE == brand_assets.BRAND_COLOR_VIOLET
        and brand_assets.BRAND_COLOR_PILLAR_DOT != brand_assets.BRAND_COLOR_STAR_BLUE
    )
    forbidden = (
        "avatarPerimeterRing",
        "radialGradient",
        "linearGradient",
        "ziggurat",
        "goldEmblemGlow",
        "goldGlowLayer",
    )
    assert all(f.lower() not in final_raw.lower() for f in forbidden)
    nobg_raw = repo_ast_cache.get_text(REPO_ROOT / "assets" / "brand" / "logo_nobg.svg")
    assert "#12002B" not in nobg_raw.upper()
    assert all(t not in nobg_raw.lower() for t in ("radialgradient", "lineargradient", "ziggurat"))
    assert all(t in nobg_raw for t in ("<mask", 'id="orbitBack"', 'id="emblemCore"', 'id="satelliteNode"'))


def test_channel_branding_contrast_pairs_and_cli_wiring(live_channel_branding_audit, repo_ast_cache):
    """Verify channel branding contrast pairs, emblem parity, Makefile targets, and CLI script."""
    report = live_channel_branding_audit["report"]
    assert report["contrast"]["ok"] is True and report["emblem_parity"]["ok"] is True
    pair_map = {p["pair"]: p for p in report["contrast"]["pairs"]}
    assert pair_map["avatar_backdrop_on_light_ui"]["ok"] is True
    sat = pair_map["avatar_satellite_star_on_circle"]
    assert sat["ok"] is True and sat["fg"] == "#0000FF" and sat["bg"] == "#FFD166"
    assert pair_map["banner_youtube_pillar_dot_on_band"]["ok"] is True
    assert pair_map["banner_facebook_pillar_dot_on_band"]["ok"] is True
    for fill in ("0000ff", "c6b4fc", "ffd166"):
        assert all(
            pair_map[f"avatar_fill_{fill}_on_{bg}"]["ok"] is True for bg in ("bg", "youtube_dark", "facebook_dark")
        )
    assert pair_map["avatar_fill_0000ff_on_bg"].get("exempt") is True
    makefile_src = repo_ast_cache.get_text(REPO_ROOT / "Makefile")
    assert "brand-assets:" in makefile_src and "qc-brand:" in makefile_src
    assert "pipeline/brand_assets.py --compile-svgs --export" in makefile_src
    assert 'manim-brand = "pipeline.brand_assets:main"' in repo_ast_cache.get_text(REPO_ROOT / "pyproject.toml")


@pytest.mark.requires_pil
def test_channel_branding_png_masters_and_avatar_raster_qc(live_channel_branding_audit):
    """Verify full raster avatar geometry (occupancy, offset, strokes) and sRGB ICC + cICP PNG masters."""
    report = live_channel_branding_audit["report"]
    av = report["avatar_geometry"]
    assert av["ok"] is True and av["radial_occupancy_pct"] <= 85.0 and av["vertical_offset_pct"] <= 3.0
    assert av["min_stroke_px"] is not None and av["min_stroke_px"] >= 30.0
    assert av["min_star_satellite_clearance_px"] is not None and av["min_star_satellite_clearance_px"] > 0.0
    masters = report["png_masters"]
    assert masters["ok"] is True, masters["violations"]
    expected_sizes = {
        "logo_avatar_1080.png": [1080, 1080],
        "banner_youtube.png": [2560, 1440],
        "banner_facebook.png": [1640, 924],
        "logo_nobg.png": [1080, 1080],
    }
    for fname, sz in expected_sizes.items():
        assert (
            masters["files"][fname]["size"] == sz
            and masters["files"][fname]["icc_bytes"] > 0
            and masters["files"][fname]["cicp_srgb"] is True
        )
    assert masters["files"]["logo_nobg.png"]["mode"] == "RGBA"


@pytest.mark.requires_pil
def test_channel_branding_negative_injections_and_headless_safety(tmp_path: Path, write_files):
    """Negative-injection tests verifying raster/CLI branding QC catches regressions and imports cleanly without manim.
    """
    from PIL import Image as pil_image

    code = (
        "import sys; sys.modules['manim'] = None; import pipeline.brand_assets as ba; assert callable(ba.brand_run_qc)"
    )
    res = subprocess.run([sys.executable, "-c", code], cwd=str(REPO_ROOT), capture_output=True, text=True, timeout=30)
    assert res.returncode == 0, res.stderr
    thin_svg = (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1080 1080">'
        '<circle cx="540" cy="540" r="200" fill="none" stroke="#fff" stroke-width="4" /></svg>'
    )
    write_files({"logo_final.svg": thin_svg, "logo_nobg.svg": thin_svg})
    full_png = tmp_path / "logo_nobg.png"
    pil_image.new("RGBA", (1080, 1080), (200, 180, 250, 255)).save(full_png)
    av_bad = brand_assets.brand_audit_avatar_geometry_and_strokes(
        tmp_path / "logo_final.svg", tmp_path / "logo_nobg.svg", full_png
    )
    assert_audit_violations(av_bad, ("stroke-width=4.0px", "radial occupancy"))
    pil_image.new("RGB", (512, 512), (18, 0, 43)).save(tmp_path / "logo_avatar_1080.png")
    masters_bad = brand_assets.brand_audit_png_masters_and_downscale(tmp_path)
    assert_audit_violations(
        masters_bad, ("expected 1080x1080", "missing PNG sRGB fallback chunk or embedded sRGB ICC profile", "cICP")
    )
    assert brand_assets.main(["--brand-dir", str(tmp_path), "--qc", "--json"]) == 1


@pytest.mark.parametrize(
    ("case_id", "pattern", "replacement", "flags", "expected_tok", "expect_neg_clearance"),
    [
        (
            "star_satellite_collision",
            r'id="satelliteNode"\s+transform="translate\([^)]+\)"',
            'id="satelliteNode" transform="translate(870.77, 492.47)"',
            0,
            "star border collides with orbital companion circle",
            True,
        ),
        (
            "orbit_ring_stroke_mismatch",
            r'(<g id="orbitBack">.*?stroke-width=")36(")',
            r"\g<1>32\g<2>",
            re.DOTALL,
            "orbit ring stroke-width mismatch",
            False,
        ),
    ],
)
def test_channel_branding_avatar_geometry_negative_injections(
    tmp_path: Path, write_files, case_id, pattern, replacement, flags, expected_tok, expect_neg_clearance
):
    """Verify avatar star-satellite clearance and orbit ring stroke parity pass live and fail on injected regressions.
    """
    assert brand_assets.AVATAR_ORBIT_START_THETA_DEG == 26.0 and brand_assets.AVATAR_ORBIT_STROKE_WIDTH == 36.0
    live_geo = brand_assets.brand_audit_avatar_geometry_and_strokes(
        REPO_ROOT / "assets" / "brand" / "logo_final.svg",
        REPO_ROOT / "assets" / "brand" / "logo_nobg.svg",
        REPO_ROOT / "assets" / "brand" / "logo_nobg.png",
    )
    assert live_geo["ok"] is True and live_geo["min_star_satellite_clearance_px"] > 0.0
    base_svg = brand_assets.brand_compile_avatar_svg(transparent=False)
    mutated = re.sub(pattern, replacement, base_svg, count=1, flags=flags)
    assert mutated != base_svg
    write_files({"logo_final.svg": mutated, "logo_nobg.svg": mutated})
    res = brand_assets.brand_audit_avatar_geometry_and_strokes(
        tmp_path / "logo_final.svg", tmp_path / "logo_nobg.svg", REPO_ROOT / "assets" / "brand" / "logo_nobg.png"
    )
    assert_audit_violations(res, (expected_tok,))
    if expect_neg_clearance:
        assert res["min_star_satellite_clearance_px"] is not None and res["min_star_satellite_clearance_px"] < 0.0


def test_channel_branding_headless_without_pil_and_full_raster_with_pil(monkeypatch):
    """Verify brand_run_qc and qc_local.check_channel_branding degrade gracefully without PIL and run full raster checks
    with PIL.
    """
    for mod in ("PIL", "PIL.Image", "PIL.ImageFilter"):
        monkeypatch.setitem(sys.modules, mod, None)
    assert brand_assets._brand_has_pil() is False
    rep = brand_assets.brand_run_qc(REPO_ROOT / "assets" / "brand")
    assert rep["ok"] is True and rep["raster_checks_skipped_no_pil"] is True
    assert rep["avatar_geometry"]["ok"] is True and rep["avatar_geometry"]["raster_checks_skipped_no_pil"] is True
    assert rep["avatar_geometry"]["min_star_satellite_clearance_px"] > 0.0
    pm = rep["png_masters"]
    assert pm["ok"] is True and pm["raster_checks_skipped_no_pil"] is True and pm["downscale"] == {}
    assert (
        pm["files"]["logo_avatar_1080.png"]["size"] == [1080, 1080]
        and pm["files"]["logo_avatar_1080.png"]["cicp_srgb"] is True
    )
    assert (
        pm["files"]["logo_nobg.png"]["mode"] == "RGBA"
        and rep["contrast"]["ok"] is True
        and rep["emblem_parity"]["ok"] is True
    )
    qc_headless = qc_local.check_channel_branding(repo_root=REPO_ROOT)
    assert qc_headless["ok"] is True and qc_headless["report"]["raster_checks_skipped_no_pil"] is True
    monkeypatch.undo()
    if brand_assets._brand_has_pil():
        full = brand_assets.brand_run_qc(REPO_ROOT / "assets" / "brand")
        assert full["ok"] is True and full["raster_checks_skipped_no_pil"] is False
        assert (
            full["avatar_geometry"]["raster_checks_skipped_no_pil"] is False
            and full["avatar_geometry"]["radial_occupancy_pct"] > 0.0
        )
        assert full["png_masters"]["raster_checks_skipped_no_pil"] is False and {"48x48", "98x98"} <= set(
            full["png_masters"]["downscale"]
        )


_BRAND_SVG_NEGATIVE_CASES = [
    (
        "banner_facebook.svg",
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1640 924"><defs><radialGradient id="orphanGrad"><stop '
        'offset="0%" stop-color="#fff"/></radialGradient></defs><g transform="translate(0, 0.75) '
        'scale(0.640625)"><text font-family="Noto Kufi Arabic">پ غوغل</text></g></svg>',
        ("Unused <defs>", "live <text>", "font-family", "non-standard Arabic", "transliteration", "scale(0.640625)"),
        None,
        (),
    ),
    (
        "logo_final.svg",
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1080 1080"><defs><radialGradient '
        'id="goldEmblemGlow"><stop offset="0%" stop-color="#FFD166"/></radialGradient></defs><g '
        'id="flatBackdrop"><rect width="1080" height="1080" fill="#12002B" /><rect width="1080" height="1080" '
        'fill="url(#goldEmblemGlow)" /><circle id="avatarPerimeterRing" cx="540" cy="540" r="522" fill="none" '
        'stroke="#4ADE80" stroke-width="32" /></g><g id="orbitBack"><path d="M 100 540 L 980 540" stroke="#4DA6FF" '
        'stroke-width="32" /></g><g id="emblemCore"><rect x="400" y="400" width="200" height="200" fill="#2A1254" '
        '/><polygon id="fivePointStarOuter" points="0,0 1,1 2,2 3,3 4,4 5,5 6,6 7,7 8,8 9,9" fill="#4DA6FF" /></g><g '
        'id="polarBeaconStar"><polygon id="fivePointStarInner" points="0,0 1,1 2,2" fill="#FFF7E6" /></g></svg>',
        (
            "avatarPerimeterRing",
            "radialGradient",
            "goldEmblemGlow",
            "#4ADE80",
            "#4DA6FF",
            "5-pointed star",
            "inner jewel",
            "canonical ring stroke",
        ),
        None,
        (),
    ),
    (
        "logo_nobg.svg",
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1080 1080"><defs><mask id="m"><rect width="1080" '
        'height="1080" fill="#FFFFFF" /></mask></defs><g id="orbitBack"><path d="M 100 540 L 980 540" '
        'stroke="#C6B4FC" stroke-width="32" /></g><g id="emblemCore" mask="url(#m)"><polygon id="fivePointStarOuter" '
        'points="0,0 1,1 2,2 3,3 4,4 5,5 6,6 7,7 8,8 9,9" fill="#0000FF" /></g><g id="orbitFront"><path d="M 100 540 '
        'L 980 540" stroke="#C6B4FC" stroke-width="36" /></g><g id="satelliteNode"><circle cx="0" cy="0" r="44" '
        'fill="#FFD166" /><polygon points="0,0 1,1 2,2 3,3 4,4 5,5 6,6 7,7 8,8 9,9" fill="#FFF7E6" /></g></svg>',
        ("secondary-color stroke #C6B4FC", "#satelliteNode missing pure blue (#0000FF)"),
        None,
        (),
    ),
    (
        "logo_nobg.svg",
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1080 1080"><g id="satelliteNode" '
        'transform="translate(800, 500)"><circle cx="0" cy="0" r="54" fill="#12002B" /></g></svg>',
        ("#12002B", "<mask>"),
        None,
        (),
    ),
    (
        "banner_youtube.svg",
        (
            '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 2560 1440">'
            '<defs><linearGradient id="g"><stop offset="0%" stop-color="#12002B"/></linearGradient></defs>'
            '<rect width="2560" height="1440" fill="url(#g)" /><g id="zigguratLegacy" />'
            '<g id="bannerEmblem" data-bbox="1650,560,1980,880" />'
            '<g id="heroTitleText" aria-label="الفرقدي العراقي" data-bbox="600,580,1500,700" />'
            f'<g id="taglineText" aria-label="{brand_assets.BRAND_LEGACY_TAGLINE_AR}" data-bbox="700,720,1400,755" />'
            '<g id="editorialPillarsText" aria-label="اقتصاد • تحليل" data-bbox="700,780,1400,810">'
            '<rect x="1000" y="785" width="3" height="20" fill="#C6B4FC" /></g>'
            '<g id="starMain" data-bbox="320,200,420,300" />'
            '<g id="starCompanion" data-bbox="440,180,500,240" /></svg>'
        ),
        ("linearGradient", "ziggurat", "Forbidden banner description", "non-tech banner topic", "vertical pipe <rect>"),
        "youtube",
        ("Forbidden #taglineText", "360px mobile glyph height"),
    ),
]


@pytest.mark.parametrize(
    ("fname", "svg_text", "expected_hyg_tokens", "safe_zone_platform", "expected_safe_tokens"),
    _BRAND_SVG_NEGATIVE_CASES,
)
def test_channel_branding_svg_hygiene_negative_injections(
    tmp_path: Path, write_files, fname, svg_text, expected_hyg_tokens, safe_zone_platform, expected_safe_tokens
):
    """Negative-injection tests for banned layers, off-palette hex, missing stroke/mask, forbidden descriptions, and
    <12px mobile text.
    """
    write_files({fname: svg_text})
    assert_audit_violations(brand_assets.brand_audit_svg_hygiene(tmp_path / fname), expected_hyg_tokens)
    if safe_zone_platform:
        assert_audit_violations(
            brand_assets.brand_audit_banner_safe_zones(tmp_path / fname, safe_zone_platform), expected_safe_tokens
        )


def test_channel_branding_contrast_and_emblem_parity_negative_injections(tmp_path: Path, write_files):
    """Negative-injection tests for emblem parity drift and low-contrast avatar/banner fills."""
    files = {
        "logo_final.svg": (
            '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1080 1080">'
            '<g id="flatBackdrop"><rect width="1080" height="1080" fill="#12002B" /></g>'
            '<g id="emblemCore"><rect x="400" y="400" width="200" height="200" fill="#2A1254" />'
            '<polygon id="fivePointStarOuter" points="0,0 1,1 2,2" fill="#4DA6FF" /></g></svg>'
        ),
    }
    for bname, vb in (("banner_youtube.svg", "0 0 2560 1440"), ("banner_facebook.svg", "0 0 1640 924")):
        files[bname] = (
            f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{vb}">'
            '<rect id="bannerBand" width="100" height="100" fill="#160836" />'
            '<g id="bannerEmblem"><rect width="10" height="10" fill="#F0B429" /></g>'
            '<g id="heroTitleText" fill="#F5F2FF" /><g id="editorialPillarsText" fill="#FFD166">'
            '<circle class="pillarDot" cx="50" cy="50" r="6" fill="#0000FF" /></g></svg>'
        )
    write_files(files)
    assert_audit_violations(
        brand_assets.brand_audit_contrast_pairs(tmp_path),
        ("avatar_fill_2a1254_on_bg", "banner_youtube_pillar_dot_on_band", "banner_facebook_pillar_dot_on_band"),
    )
    assert_audit_violations(
        brand_assets.brand_audit_emblem_color_parity(tmp_path), ("color drift", "#C6B4FC stroke", "companion star")
    )


def _make_minimal_sfnt_ttf(path: Path, us_weight_class: int) -> Path:
    """Write a minimal valid SFNT binary with an OS/2 table carrying ``usWeightClass``."""
    os2_offset = 12 + 16
    os2_data = struct.pack(">HHH", 4, 500, us_weight_class) + b"\x00" * 10
    header = struct.pack(">4sHHHH", b"\x00\x01\x00\x00", 1, 16, 0, 0)
    entry = struct.pack(">4sIII", b"OS/2", 0, os2_offset, len(os2_data))
    path.write_bytes(header + entry + os2_data)
    return path


def _resolve_or_synth_kufi_font(
    arabic_mod, weight: str, tmp_path: Path, fallback_weight_class: int
) -> tuple[Path, bool]:
    """Portably resolve an installed Noto Kufi Arabic TTF or synthesize a minimal SFNT fallback."""
    arabic_mod.resolve_kufi_font_path.cache_clear()
    try:
        resolved = Path(arabic_mod.resolve_kufi_font_path(weight))
        w_cls, is_var = arabic_mod.inspect_sfnt_weight(resolved)
        if resolved.is_file() and not is_var and w_cls == fallback_weight_class:
            return resolved, True
    except FileNotFoundError:
        pass
    return _make_minimal_sfnt_ttf(tmp_path / f"NotoKufiArabic-{weight}.ttf", fallback_weight_class), False


def test_kufi_font_weight_resolution_and_variable_font_instancing(tmp_path: Path, monkeypatch):
    """Ensure Black/Bold Kufi font resolution never degrades to Regular and instances variable fonts when available."""
    import importlib.util
    from components import arabic as arabic_mod

    reg_src, _ = _resolve_or_synth_kufi_font(arabic_mod, "Regular", tmp_path, 400)
    bold_src, bold_is_real = _resolve_or_synth_kufi_font(arabic_mod, "Bold", tmp_path, 700)
    assert arabic_mod.inspect_sfnt_weight(reg_src) == (400, False) and arabic_mod.inspect_sfnt_weight(bold_src) == (
        700,
        False,
    )
    arabic_mod.resolve_kufi_font_path.cache_clear()
    monkeypatch.setenv("NOTO_KUFI_FONT_PATH", str(reg_src))
    for fn, w in ((arabic_mod.resolve_kufi_font_path, "Bold"), (brand_assets._brand_find_kufi_font, "Black")):
        with pytest.raises(ValueError, match="usWeightClass=400 < 700"):
            fn(w)
    assert Path(arabic_mod.resolve_kufi_font_path("Regular")) == reg_src
    monkeypatch.delenv("NOTO_KUFI_FONT_PATH", raising=False)
    only_reg_dir, empty_dir = tmp_path / "only_reg", tmp_path / "empty_fonts"
    only_reg_dir.mkdir()
    empty_dir.mkdir()
    only_reg = only_reg_dir / "NotoKufiArabic-Regular.ttf"
    shutil.copy2(reg_src, only_reg)
    monkeypatch.setattr(arabic_mod, "_portable_font_dirs", lambda: [only_reg_dir])
    monkeypatch.setattr(arabic_mod.shutil, "which", lambda _cmd: "/usr/bin/fc-match")
    monkeypatch.setattr(
        arabic_mod.subprocess,
        "run",
        lambda *_a, **_kw: SimpleNamespace(stdout=f"{only_reg}\nNoto Kufi Arabic\n", returncode=0),
    )
    arabic_mod.resolve_kufi_font_path.cache_clear()
    with pytest.raises(FileNotFoundError):
        arabic_mod.resolve_kufi_font_path("Black")
    monkeypatch.setattr(arabic_mod, "_portable_font_dirs", lambda: [empty_dir])
    monkeypatch.setattr(
        arabic_mod.subprocess,
        "run",
        lambda cmd, **_kw: SimpleNamespace(
            stdout=f"{bold_src if cmd[-1].endswith('style=Bold') else only_reg}\nNoto Kufi Arabic\n", returncode=0
        ),
    )
    arabic_mod.resolve_kufi_font_path.cache_clear()
    resolved = Path(arabic_mod.resolve_kufi_font_path("Black"))
    assert resolved == bold_src and (arabic_mod.inspect_sfnt_weight(resolved)[0] or 0) >= 700
    if bold_is_real and importlib.util.find_spec("uharfbuzz") and importlib.util.find_spec("fontTools"):
        import fontTools.varLib.instancer as ft_instancer, uharfbuzz as hb
        from fontTools.ttLib import TTFont

        calls, orig_ttfont, orig_hb_font = {}, TTFont, hb.Font

        def _ttfont_with_fvar(*a, **kw):
            f = orig_ttfont(*a, **kw)
            f["fvar"] = SimpleNamespace(axes=[SimpleNamespace(axisTag="wght", minValue=100.0, maxValue=900.0)])
            return f

        def _fake_instantiate(f, axis_limits, inplace=False):
            calls["instancer_limits"] = dict(axis_limits)
            del f["fvar"]
            return f

        monkeypatch.setattr("fontTools.ttLib.TTFont", _ttfont_with_fvar)
        monkeypatch.setattr(ft_instancer, "instantiateVariableFont", _fake_instantiate)
        monkeypatch.setattr(
            hb,
            "Font",
            type(
                "_SpyHbFont",
                (orig_hb_font,),
                {"set_variations": lambda self, v: calls.__setitem__("hb_variations", dict(v))},
            ),
        )
        monkeypatch.setattr(brand_assets, "_brand_find_kufi_font", lambda _w: bold_src)
        paths, bbox = brand_assets.brand_shape_arabic_to_svg_paths(
            brand_assets.BRAND_CHANNEL_TITLE_AR, font_weight="Black", font_size=98.0
        )
        assert (
            len(paths) > 0
            and bbox[2] > bbox[0]
            and calls.get("hb_variations") == {"wght": 900.0}
            and calls.get("instancer_limits") == {"wght": 900.0}
        )
    arabic_mod.resolve_kufi_font_path.cache_clear()


@pytest.mark.parametrize(("plat", "fname"), [("youtube", "banner_youtube.svg"), ("facebook", "banner_facebook.svg")])
def test_channel_branding_banner_safe_zone_layout_and_alignment(repo_ast_cache, plat: str, fname: str):
    """Verify canonical YouTube & Facebook banners pass inset, symmetry, weight, baseline, dot clearance, and scale."""
    import xml.etree.ElementTree as ET

    svg_path = REPO_ROOT / "assets" / "brand" / fname
    res = brand_assets.brand_audit_banner_safe_zones(svg_path, plat)
    assert res["ok"] is True, (plat, res["violations"])
    bal, align = res["horizontal_balance"], res["pillars_alignment"]
    assert bal["left_inset_pct"] >= brand_assets.BANNER_SAFE_MIN_HORIZONTAL_INSET_PCT
    assert bal["right_inset_pct"] >= brand_assets.BANNER_SAFE_MIN_HORIZONTAL_INSET_PCT
    assert bal["asymmetry_pct"] <= brand_assets.BANNER_SAFE_MAX_HORIZONTAL_ASYMMETRY_PCT
    assert res["hero_title_width_height_ratio"] >= brand_assets.BANNER_HERO_TITLE_MIN_WIDTH_HEIGHT_RATIO
    assert res["pillars_stem_height_ratio"] >= brand_assets.BANNER_PILLARS_MIN_STEM_HEIGHT_RATIO
    assert len(align["pillar_baselines"]) == 3
    assert align["baseline_drift_px"] <= brand_assets.BANNER_PILLARS_MAX_BASELINE_DRIFT_PX
    assert align["max_dot_offset_px"] <= brand_assets.BANNER_PILLARS_MAX_DOT_OFFSET_PX
    assert align["min_dot_clearance_px"] >= brand_assets.BANNER_PILLARS_MIN_DOT_CLEARANCE_PX
    by_id = {e.attrib["id"]: e for e in ET.fromstring(repo_ast_cache.get_text(svg_path)).iter() if "id" in e.attrib}
    t_bb = brand_assets._brand_parse_data_bbox(by_id["heroTitleText"])
    p_bb = brand_assets._brand_parse_data_bbox(by_id["editorialPillarsText"])
    assert (p_bb[2] - p_bb[0]) < (t_bb[2] - t_bb[0])
    if plat == "facebook":
        assert bal["left_inset_px"] >= 32.0 and bal["right_inset_px"] >= 32.0 and bal["asymmetry_px"] <= 1.0
        exp_mob = round((p_bb[3] - p_bb[1]) * 360.0 / 1280.0, 2)
        assert (
            res["mobile_legibility_360px"]["editorialPillarsText"] == exp_mob >= brand_assets.MOBILE_MIN_GLYPH_HEIGHT_PX
        )


def test_channel_branding_pillars_and_alif_baseline_parity():
    """Verify canonical brand pillar copy and HarfBuzz/fontTools Alif baseline parity when installed."""
    import importlib.util

    assert len(brand_assets.BRAND_PILLARS_AR) == 3
    assert all(old not in brand_assets.BRAND_PILLARS_AR for old in ("الذكاء الاصطناعي", "البرمجة", "الأمن السيبراني"))
    assert all(f not in brand_assets.BRAND_PILLARS_LABEL_AR for f in brand_assets.BRAND_FORBIDDEN_BANNER_TOPICS_AR)
    if importlib.util.find_spec("uharfbuzz") and importlib.util.find_spec("fontTools"):
        p_a, _ = brand_assets.brand_shape_arabic_to_svg_paths(
            "الدفع الإلكتروني", font_weight="Bold", font_size=42.0, baseline_y=500.0
        )
        p_b, _ = brand_assets.brand_shape_arabic_to_svg_paths(
            "المنصات", font_weight="Bold", font_size=42.0, baseline_y=500.0
        )
        y_a = [r[3] for d in p_a if (r := brand_assets._brand_parse_alif_rect(d)) is not None]
        y_b = [r[3] for d in p_b if (r := brand_assets._brand_parse_alif_rect(d)) is not None]
        assert y_a and y_b and abs(y_a[0] - y_b[0]) <= 0.05


def _mutate_banner_facebook(fb_src: str, case_id: str) -> str:
    """Apply a named negative-injection mutation to banner_facebook.svg."""
    alif_pat = r'(<path\s+d=")M(\d+\.\d{2}) (\d+\.\d{2})H(\d+\.\d{2})V(\d+\.\d{2})H(\d+\.\d{2})Z(")'
    if case_id == "crowded_emblem":
        out, n = re.subn(
            r'(<g\s+id="bannerEmblem"\s+data-bbox=")[^"]+(")', r"\g<1>1162.00,352.50,1454.00,571.50\2", fb_src, count=1
        )
    elif case_id == "thin_hero":
        out, n = re.subn(
            r'(<g\s+id="heroTitleText"[^>]*data-bbox=")[^"]+(")',
            r"\g<1>387.36,355.20,1086.00,472.80\2",
            fb_src,
            count=1,
        )
    elif case_id == "thin_pillars":
        def _thin_alif(m):
            x_left = round(float(m.group(3)) - abs(float(m.group(4)) - float(m.group(2))) * 0.1435, 2)
            return (
                f"{m.group(1)}M{x_left:.2f} {float(m.group(2)):.2f}"
                f"H{float(m.group(3)):.2f}V{float(m.group(4)):.2f}H{x_left:.2f}Z{m.group(5)}"
            )

        out, n = re.subn(
            r'(<path\s+d=")M1070\.\d{2} (\d+\.\d{2})H(1076\.\d{2})V(\d+\.\d{2})H1070\.\d{2}Z(")',
            _thin_alif,
            fb_src,
            count=1,
        )
    elif case_id in ("drifted_baseline", "missing_alif"):
        parts = fb_src.split('class="pillarDot"')
        assert len(parts) == 3

        def _shift_alif(m):
            return (
                f"{m.group(1)}M{float(m.group(2)):.2f} {float(m.group(3)) + 3.5:.2f}"
                f"H{float(m.group(4)):.2f}V{float(m.group(5)) + 3.5:.2f}"
                f"H{float(m.group(6)):.2f}Z{m.group(7)}"
            )

        repl = _shift_alif if case_id == "drifted_baseline" else ""
        mut_last, n = re.subn(alif_pat, repl, parts[2])
        out = 'class="pillarDot"'.join([parts[0], parts[1], mut_last])
    elif case_id == "low_dot":
        out, n = re.subn(
            r'(<circle\s+class="pillarDot"\s+cx="[^"]+"\s+cy=")([^"]+)(")',
            lambda m: f"{m.group(1)}{float(m.group(2)) + 6.5:.2f}{m.group(3)}",
            fb_src,
        )
    elif case_id == "cramped_dots":
        out, n = re.subn(r'(<circle\s+class="pillarDot"[^>]*\sr=")[^"]+(")', r"\g<1>13.50\2", fb_src)
    elif case_id == "bad_dot":
        out, n = re.subn(
            r'(<circle\s+class="pillarDot"\s+)cx="[^"]+"(\s+cy="[^"]+"\s+)r="[^"]+"',
            r'\g<1>cx="bad"\2r="0"',
            fb_src,
            count=1,
        )
    elif case_id == "wide_pillars":
        out, n = re.subn(
            r'(<g\s+id="editorialPillarsText"[^>]*data-bbox=")[^"]+(")',
            r"\g<1>200.00,499.08,1076.00,548.92\2",
            fb_src,
            count=1,
        )
    else:
        raise ValueError(case_id)
    assert n >= 1
    return out


@pytest.mark.parametrize(
    ("case_id", "expected_tokens", "metric_check"),
    [
        (
            "crowded_emblem",
            ("right horizontal inset", "horizontal asymmetry"),
            lambda r: r["horizontal_balance"]["right_inset_px"] == 6.0,
        ),
        ("thin_hero", ("Hero title weight regression",), lambda r: r["hero_title_width_height_ratio"] == 5.941),
        ("thin_pillars", ("Pillar weight regression",), lambda r: r["pillars_stem_height_ratio"] == 0.1435),
        ("drifted_baseline", ("Pillar baseline drift",), lambda r: r["pillars_alignment"]["baseline_drift_px"] >= 3.0),
        ("low_dot", ("Pillar dot misalignment",), lambda r: r["pillars_alignment"]["max_dot_offset_px"] >= 6.0),
        ("missing_alif", ("Pillar baseline audit failed",), lambda r: True),
        (
            "cramped_dots",
            ("Pillar dot crowding",),
            lambda r: r["pillars_alignment"]["min_dot_clearance_px"] < brand_assets.BANNER_PILLARS_MIN_DOT_CLEARANCE_PX,
        ),
        ("bad_dot", ("Pillar dot clearance failed",), lambda r: True),
        ("wide_pillars", ("exceeds #heroTitleText width",), lambda r: True),
    ],
)
def test_channel_branding_banner_safe_zone_negative_injections(
    tmp_path: Path, repo_ast_cache, case_id, expected_tokens, metric_check
):
    """Parametrized negative-injection suite for banner safe-zone inset, weight, baseline, dot clearance, and width
    hierarchy.
    """
    fb_src = repo_ast_cache.get_text(REPO_ROOT / "assets" / "brand" / "banner_facebook.svg")
    mut_fb = tmp_path / f"banner_facebook_{case_id}.svg"
    mut_fb.write_text(_mutate_banner_facebook(fb_src, case_id), encoding="utf-8")
    res = brand_assets.brand_audit_banner_safe_zones(mut_fb, "facebook")
    assert_audit_violations(res, expected_tokens)
    assert metric_check(res)


def test_final_sweep_smartphone_decimal_bignum_width_and_hierarchy_ast_guards(
    tmp_path, live_static_ast_audit, write_files
):
    """Automated AST QC guards catch squat smartphones, raw DecimalNumber, sub-38pt bignum, max_width > 10.4, and
    inverted hierarchy.
    """
    assert live_static_ast_audit["ok"] is True, live_static_ast_audit["violations"]
    bad_src = (
        "from manim import DecimalNumber, RoundedRectangle, Text\n"
        "from chapters._helpers import ShotScene, ar_title, bignum, smartphone_mockup\n"
        "class S99Bad(ShotScene):\n    def construct(self):\n"
        "        phone_chassis = RoundedRectangle(width=4.72, height=4.45)\n"
        "        squat_call = smartphone_mockup(width=3.2, height=3.8)\n"
        "        raw_dn = DecimalNumber(9, num_decimal_places=0, mob_class=Text)\n"
        "        tiny_num = bignum('+25', size=30)\n"
        "        wide_title = ar_title('عنوان طويل', max_width=10.8)\n"
        "        wide_pill = _pill_badge('شريط واسع', max_width=11.2)\n"
        "        inverted = _editorial_context('عنوان', [], heading_size=36, body_size=40)\n"
        "        thin_hdr = _editorial_context('عنوان', [], heading_size=44, title_weight='NORMAL')\n"
        "        thin_hl = headline('عنوان رئيسي', weight='NORMAL')\n"
        "        thin_sub = ar_title('عنوان فرعي', size=38, weight='NORMAL')\n"
        "        return phone_chassis, squat_call, raw_dn, tiny_num, wide_title, wide_pill, inverted, thin_hdr, "
        "thin_hl, thin_sub\n"
    )
    hits = "\n".join(
        _scan_chapter_ast(ast.parse(bad_src, filename="shots99_bad.py"), "shots99_bad.py", is_chapter=True)
    )
    for tok in (
        "squat smartphone frame",
        "smartphone_mockup() squat dimensions",
        "drops below 38pt",
        "ar_title(max_width=10.8)",
        "_pill_badge(max_width=11.2)",
        "secondary typography (body_size=40)",
        "title weight title_weight='NORMAL'",
        "headline(weight='NORMAL')",
        "ar_title(size=38, weight='NORMAL')",
    ):
        assert tok in hits, hits
    write_files({"videos/demo/chapters/shots99_bad.py": bad_src})
    res = qc_local.audit_static_scene_and_rtl_ast(episode_dir=tmp_path / "videos" / "demo", repo_root=tmp_path)
    assert res["ok"] is False and any("DecimalNumber" in v and "Noto Kufi Arabic" in v for v in res["violations"])
    good_src = (
        "from manim import RoundedRectangle\n"
        "from chapters._helpers import ShotScene, ar_title, bignum, smartphone_mockup\n"
        "class S99Good(ShotScene):\n    def construct(self):\n"
        "        phone_w, phone_h = 2.08, 4.16\n"
        "        return RoundedRectangle(width=phone_w, height=phone_h), smartphone_mockup(width=2.10, height=4.22), "
        "bignum('25', size=38), ar_title('عنوان سليم', max_width=10.4), _editorial_context('عنوان', [], "
        "heading_size=44, body_size=28)\n"
    )
    assert _scan_chapter_ast(ast.parse(good_src, filename="shots99_good.py"), "shots99_good.py", is_chapter=True) == []


def test_apca_thresholds_alignment_and_ast_typography_rules(tmp_path: Path):
    """Unified APCA (60/45) thresholds and AST typography rules including ar_paragraph max_lines=2."""
    from components import tokens as tok

    assert qc_local.APCA_BODY_MIN_LC == tok.APCA_LC_BODY == 60.0
    assert qc_local.APCA_LARGE_TITLE_MIN_LC == tok.APCA_LC_LARGE == 45.0
    assert len(qc_local.validate_apca_contrast_pairs()) == len(tok.validate_all_apca_pairs())
    bad_ep = tmp_path / "videos" / "bad_ep"
    (bad_ep / "chapters").mkdir(parents=True)
    (bad_ep / "chapters" / "shots01_bad.py").write_text(
        "class S01Bad(ShotScene):\n    def construct(self):\n"
        "        a = DecimalNumber(5, mob_class=Text)\n"
        "        b = ar_title('عنوان', max_width=11.2)\n"
        "        c = bignum('10%', size=18)\n",
        encoding="utf-8",
    )
    bad_ast = qc_local.audit_static_scene_and_rtl_ast(episode_dir=bad_ep, repo_root=tmp_path)
    assert bad_ast["ok"] is False
    joined_bad = "\n".join(bad_ast["violations"])
    assert "DecimalNumber(..., mob_class=Text)" in joined_bad
    assert "max_width=11.2 exceeds 10.4" in joined_bad
    assert f"bignum() size=18 < {tok.MIN_FONT_SIZE}pt" in joined_bad
    ok_ep = tmp_path / "videos" / "ok_ep"
    (ok_ep / "chapters").mkdir(parents=True)
    (ok_ep / "chapters" / "shots01_ok.py").write_text(
        "class S01Ok(ShotScene):\n    def construct(self):\n"
        "        a = DecimalNumber(5, mob_class=partial(Text, font='Noto Kufi Arabic'))\n"
        "        b = ar_title('عنوان', max_width=10.4)\n"
        "        c = bignum('10%', size=38)\n",
        encoding="utf-8",
    )
    assert qc_local.audit_static_scene_and_rtl_ast(episode_dir=ok_ep, repo_root=tmp_path)["ok"] is True
    bad_para = ast.parse('r_body = ar_paragraph("تكامل وتوحيد المنصات", max_width=4.45, size=38, max_lines=2)\n')
    bad_viols = _scan_chapter_ast(bad_para, "synthetic_ch.py", is_chapter=True)
    assert any("ar_paragraph" in v and "max_lines=2" in v for v in bad_viols), bad_viols
    good_para = ast.parse(
        'r_body = fit_arabic_text("تكامل المنصات", max_width=4.70, size=38, max_lines=1, strict_single_line=True)\n'
    )
    assert _scan_chapter_ast(good_para, "synthetic_ch.py", is_chapter=True) == []


@pytest.mark.requires_manim
def test_apca_thresholds_sync_module_parity():
    """components.sync APCA thresholds stay aligned with components.tokens."""
    from components import sync as sync_mod
    from components import tokens as tok

    assert sync_mod.APCA_BODY_MIN_LC == tok.APCA_LC_BODY == 60.0
    assert sync_mod.APCA_LARGE_MIN_LC == tok.APCA_LC_LARGE == 45.0


def test_standards_readiness_requires_dual_track_ttml(tmp_path: Path):
    """standards_readiness requires valid AR + EN TTML 1.0 (fails when missing or single-track)."""
    from pipeline import captions

    no_ttml_ep = tmp_path / "videos" / "no_ttml"
    (no_ttml_ep / "captions").mkdir(parents=True)
    std_missing = qc_local.check_standards_readiness(episode_dir=no_ttml_ep, repo_root=tmp_path)
    assert std_missing["ok"] is False and std_missing["ttml_files_checked"] == 0
    assert any("captions.ar.ttml" in v for v in std_missing["violations"])
    assert any("captions.en.ttml" in v for v in std_missing["violations"])
    captions.write_ttml(
        [{"start": 0.0, "end": 2.0, "lines": ["اختبار عربي 2026"]}],
        no_ttml_ep / "captions" / "captions.ar.ttml",
        language="ar",
        apply_rtl=True,
    )
    std_half = qc_local.check_standards_readiness(episode_dir=no_ttml_ep, repo_root=tmp_path)
    assert std_half["ok"] is False and any("captions.en.ttml" in v for v in std_half["violations"])
    captions.write_ttml(
        [{"start": 0.0, "end": 2.0, "lines": ["English test 2026"]}],
        no_ttml_ep / "captions" / "captions.en.ttml",
        language="en",
        apply_rtl=False,
    )
    std_ok = qc_local.check_standards_readiness(episode_dir=no_ttml_ep, repo_root=tmp_path)
    assert std_ok["ok"] is True and std_ok["ttml_files_checked"] == 2


@pytest.mark.requires_pil
@pytest.mark.parametrize("breach_box,exp_breach", [((144, 80, 164, 123), True), (None, False)])
def test_visual_qc_top_left_logo_clearance_24px(tmp_path: Path, breach_box, exp_breach):
    """Pixel guard rejects foreground text pixels entering the 24px HD buffer around the top-left logo."""
    from PIL import Image as pil_image, ImageDraw as pil_draw

    frame = pil_image.new("RGB", (1280, 720), (14, 6, 32))
    draw = pil_draw.Draw(frame)
    draw.rectangle((420, 280, 959, 419), fill=(244, 240, 232))
    if breach_box:
        draw.rectangle(breach_box, fill=(244, 240, 232))
    png = tmp_path / ("logo_breach.png" if exp_breach else "logo_clean.png")
    frame.save(png)
    with pil_image.open(png) as im:
        res = qc_local._evaluate_png_visual_qc(im, png)
    has_breach = any("logo 24px safe-box clearance breach" in v for v in res["violations"])
    assert has_breach is exp_breach
    if exp_breach:
        assert not res["ok"]
    else:
        assert res["logo_clearance_ratio"] == 0.0


# ---------------------------------------------------------------------------
# Security Guards, QC Optimization & Repo Hygiene Regression Tests
# ---------------------------------------------------------------------------


def test_svg_chromium_isolation_and_imagemagick_guards(tmp_path: Path, monkeypatch):
    """Verify Chromium isolation flags, ImageMagick --/svg: guard, and rasterize_svg_chromium."""
    from components import icons
    from pipeline import common

    iso = common.CHROMIUM_SVG_ISOLATION_ARGS
    assert "--proxy-bypass-list=<-loopback>" in iso
    assert "--proxy-bypass-list=" not in iso
    assert all(not (a.startswith("--proxy-bypass-list=") and "*" in a) for a in iso)
    assert icons._CHROMIUM_NETWORK_ISOLATION_ARGS == common.CHROMIUM_SVG_ISOLATION_ARGS
    im_cmds: list[list[str]] = []
    monkeypatch.setattr(shutil, "which", lambda name: "/usr/bin/magick" if name == "magick" else None)
    monkeypatch.setattr(
        subprocess, "run", lambda cmd, **kw: (im_cmds.append(list(cmd)), subprocess.CompletedProcess(cmd, 1))[1]
    )
    icons._try_cli_svg_rasterizers(tmp_path / "in.svg", tmp_path / "out.png", 128, 10)
    assert im_cmds and "--" not in im_cmds[0] and "-resize" in im_cmds[0]
    assert any(arg.startswith("svg:") for arg in im_cmds[0])
    monkeypatch.undo()
    bad_svgs = [
        (
            '<!DOCTYPE svg PUBLIC "-//W3C//DTD SVG 1.1//EN" '
            '"http://www.w3.org/Graphics/SVG/1.1/DTD/svg11.dtd">'
            '<svg xmlns="http://www.w3.org/2000/svg"/>'
        ),
        '<!ENTITY xxe SYSTEM "file:///etc/passwd"><svg xmlns="http://www.w3.org/2000/svg"/>',
        '<svg xmlns="http://www.w3.org/2000/svg"><script>alert(1)</script></svg>',
        '<svg xmlns="http://www.w3.org/2000/svg"><image href="http://127.0.0.1/a.png"/></svg>',
        '<svg xmlns="http://www.w3.org/2000/svg"><image href="https://evil.example/a.png"/></svg>',
        '<svg xmlns="http://www.w3.org/2000/svg"><image href="file:///etc/passwd"/></svg>',
    ]
    for idx, payload in enumerate(bad_svgs):
        bad_p = tmp_path / f"evil_{idx}.svg"
        bad_p.write_text(payload, encoding="utf-8")
        with pytest.raises(ValueError):
            common.rasterize_svg(bad_p, tmp_path / f"evil_{idx}.png", backends=("chromium",), chromium_bin="/bin/true")
    good_svg = tmp_path / "good.svg"
    good_svg.write_text(
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 10 10"><rect width="10" height="10"/></svg>',
        encoding="utf-8",
    )
    seen_tmp_paths: list[Path] = []

    def _fake_chromium_run(cmd, **kw):
        uri = str(cmd[-1])
        assert uri != good_svg.resolve().as_uri()
        tmp_svg_file = Path(uri.removeprefix("file://"))
        seen_tmp_paths.append(tmp_svg_file)
        assert tmp_svg_file.is_file()
        shot_arg = next(a for a in cmd if str(a).startswith("--screenshot="))
        Path(shot_arg.split("=", 1)[1]).write_bytes(b"\x89PNG\r\n\x1a\nFAKEPNG")
        return subprocess.CompletedProcess(cmd, 0, stdout="", stderr="")

    monkeypatch.setattr(common, "run_subprocess", _fake_chromium_run)
    out_png = common.rasterize_svg(
        good_svg, tmp_path / "good.png", backends=("chromium",), chromium_bin="/usr/bin/chromium"
    )
    assert out_png.is_file() and seen_tmp_paths and not seen_tmp_paths[0].exists()


def test_rasterize_svg_atomic_replace_and_64mp_bomb_guard(tmp_path: Path, monkeypatch):
    """_rasterize_svg_to_png writes atomically via os.replace and _open_image_safe enforces the 64MP cap."""
    from components import icons, realmedia

    good_svg = tmp_path / "good.svg"
    good_svg.write_text(
        '<svg xmlns="http://www.w3.org/2000/svg" width="32" height="32"><rect width="32" height="32" '
        'fill="#F0B429"/></svg>',
        encoding="utf-8",
    )
    out_png = tmp_path / "good.png"
    replace_calls: list[tuple[Path, Path]] = []
    real_replace = os.replace

    def _spy_replace(src, dst):
        replace_calls.append((Path(src), Path(dst)))
        return real_replace(src, dst)

    def _fake_cli(_tmp_svg: Path, target_tmp_png: Path, _size: int, _timeout: int) -> bool:
        assert target_tmp_png != out_png and target_tmp_png.parent == out_png.parent
        if realmedia.Image is not None:
            realmedia.Image.new("RGBA", (32, 32), (240, 180, 41, 255)).save(target_tmp_png)
        else:
            target_tmp_png.write_bytes(b"\x89PNG\r\n\x1a\n" + b"\x00" * 24)
        return True

    monkeypatch.setattr(icons.os, "replace", _spy_replace)
    monkeypatch.setattr(icons, "_try_cli_svg_rasterizers", _fake_cli)
    monkeypatch.setattr(icons, "_try_browser_svg_rasterizers", lambda *a, **k: False)
    monkeypatch.setitem(sys.modules, "cairosvg", None)
    assert icons._rasterize_svg_to_png(good_svg, out_png, size=64) is True
    assert out_png.exists() and out_png.stat().st_size > 0 and len(replace_calls) == 1
    assert replace_calls[0][1] == out_png.resolve() and replace_calls[0][0].parent == out_png.resolve().parent
    assert not replace_calls[0][0].exists()
    assert realmedia.MAX_IMAGE_PIXELS == 120_000_000
    if realmedia.Image is not None:
        img_mod = realmedia.Image
        assert img_mod.MAX_IMAGE_PIXELS == 120_000_000
        small_img = tmp_path / "small.png"
        img_mod.new("RGB", (64, 64), (18, 0, 43)).save(small_img)
        assert realmedia._open_image_safe(small_img, "RGB").size == (64, 64)
        monkeypatch.setattr(realmedia.Image, "open", lambda _p: FakeBombImage(size=(12000, 11000)))
        with pytest.raises((ValueError, img_mod.DecompressionBombError)):
            realmedia._open_image_safe(small_img, "RGB")


@pytest.mark.requires_manim
@pytest.mark.requires_numpy
def test_product_logo_containment_and_iraq_map_svg_sanitization(tmp_path: Path, monkeypatch, write_files):
    """Verify load_product_logo path containment and iraq_map_mob strict SVG sanitization."""
    from components.icons import load_product_logo

    ep_root = str(REPO_ROOT / "videos" / "iraq-digital-govt")
    if ep_root not in sys.path:
        sys.path.insert(0, ep_root)
    for bad_path in ("../brand/logo_nobg.svg", "/etc/passwd"):
        with pytest.raises(ValueError):
            load_product_logo(bad_path)
    bad_svgs = [
        '<!DOCTYPE svg [<!ENTITY xxe SYSTEM "file:///etc/passwd">]><svg xmlns="http://www.w3.org/2000/svg"/>',
        '<!DOCTYPE svg PUBLIC "-//W3C//DTD SVG 1.1//EN" "http://www.w3.org/Graphics/SVG/1.1/DTD/svg11.dtd" [<!ENTITY '
        'xxe SYSTEM "file:///etc/passwd">]><svg xmlns="http://www.w3.org/2000/svg"/>',
        '<svg xmlns="http://www.w3.org/2000/svg"><script>alert(1)</script></svg>',
        '<svg xmlns="http://www.w3.org/2000/svg"><image href="https://evil.example/a.png"/></svg>',
        '<svg xmlns="http://www.w3.org/2000/svg"><image href="file:///etc/passwd"/></svg>',
    ]
    write_files({f"products/bad_{i}.svg": p for i, p in enumerate(bad_svgs)})
    for idx in range(len(bad_svgs)):
        with pytest.raises(ValueError):
            load_product_logo(f"bad_{idx}.svg", products_dir=tmp_path / "products")
    fake_real, fake_cache = tmp_path / "real", tmp_path / "cache"
    (fake_real / "extra-sources").mkdir(parents=True)
    fake_cache.mkdir()
    from chapters import shots03_cloud

    monkeypatch.setattr(shots03_cloud, "REAL_ROOT", fake_real)
    monkeypatch.setattr(shots03_cloud.CH02_PLATES, "cache_dir", fake_cache)
    map_svg = fake_real / "extra-sources" / "s18-iraq-map-nordnordwest.svg"
    for payload in bad_svgs:
        map_svg.write_text(payload, encoding="utf-8")
        with pytest.raises(ValueError):
            shots03_cloud.iraq_map_mob()
    map_svg.write_text(
        '<?xml version="1.0" encoding="utf-8"?>\n'
        '<!DOCTYPE svg PUBLIC "-//W3C//DTD SVG 1.1//EN" "http://www.w3.org/Graphics/SVG/1.1/DTD/svg11.dtd">\n'
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100"><path fill="#FEFEE9" d="M 10 10 L 90 10 L 50 '
        '90 Z"/></svg>',
        encoding="utf-8",
    )
    assert shots03_cloud.iraq_map_mob(height=2.0) is not None and (fake_cache / "iraq_only.svg").exists()


@pytest.mark.requires_manim
@pytest.mark.requires_numpy
@pytest.mark.requires_pil
def test_64mp_decompression_bomb_cap_across_all_image_loaders(tmp_path: Path):
    """132 MP (12000x11000) PNG is rejected before full decode across all pipeline/component image loaders."""
    from components import plates, realmedia

    real_dir = tmp_path / "real"
    real_dir.mkdir(parents=True)
    bomb_png = real_dir / "bomb_132mp.png"
    ihdr = struct.pack(">IIBBBBB", 12000, 11000, 8, 2, 0, 0, 0)
    bomb_png.write_bytes(b"\x89PNG\r\n\x1a\n" + struct.pack(">I", 13) + b"IHDR" + ihdr + b"\x00\x00\x00\x00")
    with pytest.raises(ValueError, match="max pixel cap"):
        plates.open_asset_rgb(real_dir, "real", "bomb_132mp.png", allow_remote=False)
    with pytest.raises((ValueError, realmedia.Image.DecompressionBombError), match="max pixel cap"):
        realmedia._open_image_safe(bomb_png)
    ch_dir = real_dir / "ch01"
    ch_dir.mkdir(parents=True)
    (ch_dir / "bomb.png").write_bytes(bomb_png.read_bytes())
    eng = plates.ChapterPlateEngine("ch01", real_root=real_dir, offline=True)
    with pytest.raises(ValueError, match="max pixel cap"):
        eng.open("bomb.png")
    with pytest.raises(ValueError, match="max pixel cap"):
        icons._trim_transparent_png(bomb_png, tmp_path / "trimmed.png")
    with pytest.raises(ValueError, match="max pixel cap"):
        media_selector._prepare_working_rgb_image(bomb_png, max_width=512)
    with pytest.raises(ValueError, match="max pixel cap"):
        media_selector.classify_cached_asset_category(bomb_png)


def test_manim_offline_env_and_gemini_tts_opener_hardening(tmp_path: Path, monkeypatch):
    """MANIM_OFFLINE=1 blocks all outbound callers; Gemini TTS opener disables proxies & 3xx redirects."""
    import base64
    import urllib.request
    from pipeline import audio_master, common

    monkeypatch.setenv("MANIM_OFFLINE", "1")
    assert common.is_offline_mode() is True
    allowed = {
        "commons.wikimedia.org",
        "api.openverse.org",
        "www.loc.gov",
        "images-api.nasa.gov",
        "pixabay.com",
        "api.pexels.com",
        "api.unsplash.com",
        "api.si.edu",
        "api.wellcomecollection.org",
        "archive.org",
    }
    fetch_fns = [
        getattr(media_selector, f"fetch_{s}_candidates")
        for s in (
            "wikimedia",
            "openverse",
            "loc",
            "nasa",
            "wellcome",
            "archive_org",
            "multidomain_4k",
        )
    ]
    for fn, args in [
        (media_selector._safe_ai_http_request, ("GET", "https://api.openai.com/v1/models")),
        (media_selector._safe_http_get, ("https://commons.wikimedia.org/w/api.php", allowed)),
        (media_selector._safe_http_head, ("https://commons.wikimedia.org/w/api.php", allowed)),
        (media_selector.download_verified_image, ("https://commons.wikimedia.org/a.jpg", tmp_path / "x.jpg", allowed)),
        *((fn, ("baghdad", allowed)) for fn in fetch_fns),
    ]:
        with pytest.raises(common.OfflineModeError):
            fn(*args)
    with pytest.raises(common.OfflineModeError):
        audio_master.synthesize_gemini_tts(tmp_path / "tts.wav", text="مرحبا")
    monkeypatch.delenv("MANIM_OFFLINE", raising=False)
    monkeypatch.setenv("HTTP_PROXY", "http://127.0.0.1:9999")
    monkeypatch.setenv("HTTPS_PROXY", "http://127.0.0.1:9999")
    opener = audio_master._build_gemini_tts_opener()
    assert not any(isinstance(h, urllib.request.ProxyHandler) and h.proxies for h in opener.handlers)
    redir_handlers = [h for h in opener.handlers if isinstance(h, audio_master._NoRedirectHandler)]
    assert redir_handlers
    with pytest.raises(RuntimeError, match="redirect"):
        redir_handlers[0].redirect_request(
            urllib.request.Request("https://generativelanguage.googleapis.com/v1beta/models/x:generateContent"),
            None,
            302,
            "Found",
            {},
            "https://evil.example/steal",
        )
    monkeypatch.delenv("HTTP_PROXY", raising=False)
    monkeypatch.delenv("HTTPS_PROXY", raising=False)
    pcm_b64 = base64.b64encode(b"\x00\x00" * 240).decode("ascii")
    res = audio_master.synthesize_gemini_tts(
        tmp_path / "ok.wav",
        text="اختبار التوليد الصوتي",
        transport=lambda url, payload, headers, timeout: {
            "candidates": [{"content": {"parts": [{"inlineData": {"data": pcm_b64}}]}}]
        },
    )
    assert Path(res["out_wav"]).is_file() and res["chunk_count"] == 1


@pytest.mark.requires_pil
@pytest.mark.requires_numpy
def test_atomic_writes_and_private_temp_dirs_across_hardened_modules(tmp_path: Path, repo_ast_cache):
    """Zero non-atomic write_text/write_bytes in hardened modules, private temp dirs, and atomic PNG saves."""
    from PIL import Image as pil_image
    from pipeline import build_video

    for rel_path in (
        "components/sync.py",
        "pipeline/package_delivery.py",
        "pipeline/audio_master.py",
        "pipeline/captions.py",
        "pipeline/localization_and_publish.py",
        "pipeline/qc_core.py",
        "pipeline/qc_local.py",
        "pipeline/align.py",
    ):
        for node in ast.walk(repo_ast_cache.get_tree(REPO_ROOT / rel_path)):
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute):
                assert node.func.attr not in ("write_text", "write_bytes"), (
                    f"Direct {node.func.attr}() found in {rel_path}:{node.lineno}"
                )

    def _is_tmp_dir(n):
        return isinstance(n, ast.Call) and (
            (isinstance(n.func, ast.Attribute) and n.func.attr == "TemporaryDirectory")
            or (isinstance(n.func, ast.Name) and n.func.id == "TemporaryDirectory")
        )

    bv_tree = repo_ast_cache.get_tree(REPO_ROOT / "pipeline" / "build_video.py")
    assert any(
        _is_tmp_dir(n)
        and any(
            kw.arg == "prefix"
            and isinstance(kw.value, ast.JoinedStr)
            and any(isinstance(v, ast.Constant) and v.value == "ffmpeg_2pass_" for v in kw.value.values)
            and any(isinstance(v, ast.Constant) and v.value == "_" for v in kw.value.values)
            for kw in n.keywords
        )
        for n in ast.walk(bv_tree)
    )
    pd_tree = repo_ast_cache.get_tree(REPO_ROOT / "pipeline" / "package_delivery.py")
    assert "_c2pa_clean" not in repo_ast_cache.string_constants(pd_tree)
    assert any(
        _is_tmp_dir(n)
        and any(
            kw.arg == "prefix" and isinstance(kw.value, ast.Constant) and kw.value.value == "c2pa_clean_"
            for kw in n.keywords
        )
        for n in ast.walk(pd_tree)
    )
    p_a, p_b = tmp_path / "a.png", tmp_path / "b.png"
    pil_image.new("RGB", (64, 36), (20, 10, 50)).save(p_a)
    pil_image.new("RGB", (64, 36), (30, 20, 60)).save(p_b)
    assert build_video._apply_layout_overlay(p_a, tmp_path / "overlay.png").is_file()
    assert Path(build_video._compute_visual_diff(p_a, p_b, tmp_path / "diff.png")["diff_image"]).is_file()


def test_qc_local_headless_score_5_suite_registry_and_sources_tool_episode_config(tmp_path: Path, write_json):
    """Verify 5-suite ROOT_TEST_SUITES, headless-aware scoring, and episode.json-parameterized sources_tool."""
    from pipeline import sources_tool

    assert not hasattr(qc_local, "ROOT_TEST_SUITES")
    discovered_suites = qc_local.discover_root_test_suites(REPO_ROOT)
    assert len(discovered_suites) == 5 and "tests/test_suite_chapters_shots.py" in discovered_suites
    score_info = qc_local.compute_quality_score(
        [
            {"name": "static_lint", "ok": True, "detail": "ok"},
            {
                "name": "root_pytest",
                "ok": False,
                "environment_skipped": True,
                "skipped_count": 8,
                "points_override": 12,
                "detail": "8 skipped (headless)",
            },
        ],
        weights={"static_lint": 20, "root_pytest": 20},
    )
    assert (
        score_info["skipped_checks"] == ["root_pytest"] and score_info["score"] == 32 and score_info["max_score"] == 40
    )
    report_txt = qc_local.format_quality_score_report(score_info)
    assert "headless" in report_txt.lower() and "[SKIP]" in report_txt
    ver_cfg = sources_tool.load_episode_verification_config("iraq-digital-govt")
    assert ver_cfg["log_filename"] == "verification-round36.md"
    assert frozenset(ver_cfg["unresolved_item_numbers"]) == sources_tool.UNRESOLVED_ITEM_NUMBERS
    assert frozenset(ver_cfg["unresolved_category_b_numbers"]) == sources_tool.UNRESOLVED_CATEGORY_B_NUMBERS
    assert frozenset(ver_cfg["single_source_pending_numbers"]) == sources_tool.SINGLE_SOURCE_PENDING_NUMBERS
    assert len(sources_tool.METADATA_FORBIDDEN_CAT_B_PATTERNS) >= 5
    write_json(
        tmp_path / "videos" / "custom-ep" / "episode.json",
        {
            "slug": "custom-ep",
            "verification": {
                "log_filename": "custom-ver.md",
                "unresolved_item_numbers": [1, 2],
                "unresolved_category_b_numbers": [1],
                "single_source_pending_numbers": [2],
            },
        },
    )
    custom_cfg = sources_tool.load_episode_verification_config("custom-ep", repo_root=tmp_path)
    assert custom_cfg["log_filename"] == "custom-ver.md" and list(custom_cfg["unresolved_item_numbers"]) == [1, 2]
    assert list(custom_cfg["unresolved_category_b_numbers"]) == [1] and list(
        custom_cfg["single_source_pending_numbers"]
    ) == [2]


@pytest.mark.parametrize(
    ("touch_rel", "expected_ok", "expected_stale"),
    [
        ("components/sync.py", True, set()),
        ("components/layout.py", True, set()),
        ("components/charts.py", False, {"ch01_S01Alpha.png"}),
        ("videos/demo/chapters/shots02_gamma.py", False, {"ch02_S09Gamma.png"}),
        ("components/shot_helpers.py", False, {"ch01_S01Alpha.png", "ch02_S09Gamma.png"}),
    ],
)
def test_clip_freshness_mtime_scope_and_visual_module_tracking(
    tmp_path: Path, write_files, touch_rel, expected_ok, expected_stale
):
    """Verify mtime-based clip freshness excludes linter modules and tracks visual/chapter/helper modules per-shot."""
    expected_visual = {"arabic.py", "badges.py", "charts.py", "layout.py", "plates.py", "realmedia.py", "three_d.py"}
    assert expected_visual <= qc_visual._VISUAL_COMPONENT_FILES and not (
        expected_visual & qc_visual._ADVISORY_COMPONENT_FILES
    )
    png_bytes = (
        b"\x89PNG\r\n\x1a\n"
        + struct.pack(">I", 13)
        + b"IHDR"
        + struct.pack(">IIBBBBB", 1280, 720, 8, 2, 0, 0, 0)
        + b"\x00\x00\x00\x00"
    )
    files = {
        "videos/demo/clips/ch01_S01Alpha.png": png_bytes,
        "videos/demo/clips/ch02_S09Gamma.png": png_bytes,
        "videos/demo/chapters/shots01_alpha.py": (
            "from components.charts import bar_chart_rtl\nclass S01Alpha:\n"
            "    def build(self): return bar_chart_rtl()\n"
        ),
        "videos/demo/chapters/shots02_gamma.py": "class S09Gamma:\n    def build(self): return 42\n",
        "components/sync.py": "LINT = 1\n",
        "components/layout.py": "HELPER = 1\n",
        "components/charts.py": "def bar_chart_rtl(): return 1\n",
        "components/shot_helpers.py": "STYLE = 1\n",
    }
    repo = write_files(files, root=tmp_path / "repo")
    base_t = 1_700_000_000
    for rel in files:
        os.utime(repo / rel, (base_t, base_t))
    os.utime(repo / touch_rel, (base_t + 900, base_t + 900))
    res = qc_local.check_clip_freshness(episode_dir=repo / "videos" / "demo", repo_root=repo, strict=True)
    assert res["ok"] is expected_ok and set(res["stale_clips"]) == expected_stale and res["warnings"] == []


def test_brand_assets_xml_xxe_rejection_and_shared_ast_cache(tmp_path):
    """brand_assets SVG audits reject DTD/ENTITY/XXE before XML parsing, and parse_ast_cached invalidates on edit."""
    from pipeline import brand_assets, common

    xxe_svg = tmp_path / "evil.svg"
    xxe_svg.write_text(
        '<?xml version="1.0"?><!DOCTYPE svg [<!ENTITY xxe SYSTEM "file:///etc/passwd">]>'
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1080 1080"><title>&xxe;</title></svg>',
        encoding="utf-8",
    )
    r_hyg = brand_assets.brand_audit_svg_hygiene(xxe_svg)
    assert r_hyg["ok"] is False
    r_safe = brand_assets.brand_audit_banner_safe_zones(xxe_svg, platform="youtube")
    assert r_safe["ok"] is False
    r_av = brand_assets.brand_audit_avatar_geometry_and_strokes(xxe_svg, xxe_svg, tmp_path / "missing.png")
    assert r_av["ok"] is False
    py_file = tmp_path / "sample.py"
    py_file.write_text("x = 1\n", encoding="utf-8")
    t1 = common.parse_ast_cached(py_file)
    t2 = common.parse_ast_cached(py_file)
    assert t1 is t2
    py_file.write_text("x = 12345\n", encoding="utf-8")
    t3 = common.parse_ast_cached(py_file)
    assert t3 is not t1
    bad_src = (
        "def build_deduction_bar(fee_frac):\n"
        "    clamped = max(0.08, fee_frac)\n"
        "    phone_box = RoundedRectangle(width=3.0, height=3.0)\n"
        "    return clamped, phone_box\n"
    )
    bad_tree = ast.parse(bad_src, filename="bad_shot.py")
    bad_hits = _scan_chapter_ast(bad_tree, "bad_shot.py", is_chapter=True)
    assert any("proportional bar minimum-clamp floor" in h for h in bad_hits)
    assert any("squat smartphone frame" in h for h in bad_hits)


def test_pipeline_primitives_consolidation_and_god_function_cap(repo_ast_cache):
    """Verify canonical primitives in common.py, zero legacy wrappers in brand_assets.py, and <150 LOC cap."""
    from pipeline import brand_assets, common

    assert hasattr(common, "rasterize_svg") and not hasattr(common, "rasterize_svg_chromium")
    assert hasattr(common, "project_export_profile") and hasattr(common, "resolve_export_profile")
    assert not hasattr(brand_assets, "_brand_atomic_write_text")
    assert not hasattr(brand_assets, "_brand_rasterize_svg_exact")
    brand_tree = repo_ast_cache.get_tree(REPO_ROOT / "pipeline" / "brand_assets.py")
    assert not any(
        isinstance(n, ast.Call)
        and isinstance(n.func, ast.Attribute)
        and n.func.attr == "run"
        and isinstance(n.func.value, ast.Name)
        and n.func.value.id == "subprocess"
        for n in ast.walk(brand_tree)
    )
    for fname in ("pipeline/brand_assets.py", "pipeline/qc_local.py"):
        tree = repo_ast_cache.get_tree(REPO_ROOT / fname)
        oversized = [
            (n.name, n.end_lineno - n.lineno + 1)
            for n in ast.walk(tree)
            if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and (n.end_lineno - n.lineno + 1) >= 150
        ]
        assert oversized == [], f"Oversized functions in {fname}: {oversized}"
    for view in ("mastering", "pre_upload", "qc_core", "qc_local"):
        prof = common.resolve_export_profile("youtube-8k60", view=view, allow_auto=False)
        assert prof["name"] == "youtube-8k60"


def test_episode_editorial_rules_data_driven_not_hardcoded(tmp_path, repo_ast_cache):
    """Verify ministry naming rules live in episode.json rather than hardcoded in qc_core.py / qc_local.py."""
    for fname in ("pipeline/qc_core.py", "pipeline/qc_local.py"):
        strings = repo_ast_cache.string_constants(repo_ast_cache.get_tree(REPO_ROOT / fname))
        assert not any("وزارة\\s+الحوكمة" in s or "وزارة الحوكمة والاقتصاد الرقمي" in s for s in strings)
        assert not any("وزارة\\s+الاقتصاد\\s+الرقمي\\s+والحوكمة" in s for s in strings)
    iraq_plugin = episode.load_episode_plugin("iraq-digital-govt", repo_root=REPO_ROOT)
    assert iraq_plugin is not None and iraq_plugin.editorial_rules.forbidden_terms
    assert qc_core.scan_editorial_policy_text(
        "أعلنت وزارة الحوكمة والاقتصاد الرقمي عن مبادرة جديدة",
        editorial_rules=iraq_plugin.editorial_rules,
    )
    assert (
        qc_core.scan_editorial_policy_text("أعلنت وزارة الحوكمة والاقتصاد الرقمي عن مبادرة جديدة", editorial_rules=None)
        == []
    )
    ep_dir = tmp_path / "videos" / "generic-episode"
    ep_dir.mkdir(parents=True)
    (ep_dir / "episode.json").write_text(
        json.dumps({"slug": "generic-episode", "title_ar": "حلقة عامة", "chapters": []}), encoding="utf-8"
    )
    (ep_dir / "metadata_seo.md").write_text(
        "## 1. Title\n- **العنوان الأساسي:** تجربة عامة لوزارة الاقتصاد الرقمي والحوكمة\n"
        "## 3. Description\nوصف تفصيلي كافٍ للاختبار يتجاوز أربعين حرفاً بوضوح تام.\n"
        "00:00 المقدمة\n",
        encoding="utf-8",
    )
    (ep_dir / "captions").mkdir()
    (ep_dir / "captions" / "captions.ar.srt").write_text(
        "1\n00:00:00,000 --> 00:00:05,000\nالمقدمة\n", encoding="utf-8"
    )
    res = qc_delivery._audit_metadata_seo(ep_dir, "videos/generic-episode", [])
    assert not any("non-canonical term" in v for v in res["violations"])


def test_manifest_progressive_8k_ratio_screening_flags_and_disk_ocr_gate(tmp_path: Path, monkeypatch):
    """Pure-Python: verify min_native_8k_ratio gate, non-empty screening_flags rejection, and on-disk OCR screening."""
    assert qc_local.MAX_IMAGE_PIXELS == 120_000_000
    assert qc_local.MIN_MANIFEST_NATIVE_8K_RATIO >= 0.45
    entries = [
        make_manifest_entry(
            path="a8k.jpg",
            source_width=7680,
            source_height=4320,
            is_8k=True,
            source_url="https://upload.wikimedia.org/wikipedia/commons/a/a1/Baghdad_A8k.jpg",
        ),
        make_manifest_entry(
            path="b4k.jpg",
            source_width=4096,
            source_height=2304,
            is_8k=False,
            source_url="https://upload.wikimedia.org/wikipedia/commons/a/a2/Baghdad_B4k.jpg",
        ),
    ]
    mpath = tmp_path / "m.json"
    mpath.write_text(json.dumps(entries), encoding="utf-8")
    ok_res = qc_local.check_media_manifest_native_resolution(
        manifest_path=mpath, repo_root=tmp_path, min_native_8k_ratio=0.44
    )
    assert ok_res["ok"] is True and ok_res["native_8k_count"] == 1 and ok_res["native_8k_ratio"] == 0.5
    low_res = qc_local.check_media_manifest_native_resolution(
        manifest_path=mpath, repo_root=tmp_path, min_native_8k_ratio=0.60
    )
    assert low_res["ok"] is False and any("min_native_8k_ratio" in v for v in low_res["violations"])
    flagged = [make_manifest_entry(path="flagged.jpg", screening_flags=["ocr_watermark:dci"])]
    mpath.write_text(json.dumps(flagged), encoding="utf-8")
    flag_res = qc_local.check_media_manifest_native_resolution(manifest_path=mpath, repo_root=tmp_path)
    assert flag_res["ok"] is False and any("screening_flags" in v for v in flag_res["violations"])
    disk_img = tmp_path / "assets" / "real" / "ocr_bad.jpg"
    disk_img.parent.mkdir(parents=True, exist_ok=True)
    disk_img.write_bytes(b"\xff\xd8\xff\xe0" + b"\x00" * 32 + b"\xff\xd9")
    sha = hashlib.sha256(disk_img.read_bytes()).hexdigest()
    mpath.write_text(json.dumps([make_manifest_entry(path="ocr_bad.jpg", content_sha256=sha)]), encoding="utf-8")
    monkeypatch.setattr(
        media_selector,
        "screen_image_for_watermarks_and_logos",
        lambda _p: {"passed": False, "flags": ["ocr_watermark:winter quilt"]},
    )
    ocr_res = qc_local.check_media_manifest_native_resolution(manifest_path=mpath, repo_root=tmp_path)
    assert ocr_res["ok"] is False and any("on-disk OCR/watermark" in v for v in ocr_res["violations"])


@pytest.mark.requires_pil
def test_audit_portraits_default_metadata_self_ref_url_and_shot_layout_parity(tmp_path: Path, clean_synthetic_portrait):
    """Verify audit_portraits defaults require_metadata=True, rejects self-referential URLs, and enforces shot layout
    parity.
    """
    root = tmp_path / "p_repo"
    ep_dir = root / "videos" / qc_local.DEFAULT_EPISODE_SLUG
    (ep_dir / "chapters").mkdir(parents=True)
    (ep_dir / "episode_config.py").write_text('PORTRAIT_REGISTRY = {"s": "speaker.png"}\n', encoding="utf-8")
    p = root / "assets" / "people" / "speaker.png"
    p.parent.mkdir(parents=True)
    clean_synthetic_portrait.save(p, "PNG")
    res_missing = qc_local.audit_portraits(repo_root=root)
    assert res_missing["ok"] is False and any("portraits_metadata.json" in v for v in res_missing["violations"])
    sha = hashlib.sha256(p.read_bytes()).hexdigest()
    meta_path = root / "assets" / "people" / "portraits_metadata.json"
    meta_path.write_text(
        json.dumps(
            {
                "portraits": {
                    "speaker.png": {
                        "sha256": sha,
                        "capture_type": "formal_headshot",
                        "pose": "composed_non_speaking",
                        "source_url": "https://github.com/mustafa-phd/manim/blob/main/assets/people/speaker.png",
                    }
                }
            }
        ),
        encoding="utf-8",
    )
    res_selfref = qc_local.audit_portraits(repo_root=root)
    assert res_selfref["ok"] is False and any("self-referential" in v for v in res_selfref["violations"])
    meta_path.write_text(
        json.dumps(
            {
                "portraits": {
                    "speaker.png": {
                        "sha256": sha,
                        "capture_type": "formal_headshot",
                        "pose": "composed_non_speaking",
                        "source_url": "https://upload.wikimedia.org/wikipedia/commons/a/a1/Speaker.jpg",
                    }
                }
            }
        ),
        encoding="utf-8",
    )
    (ep_dir / "chapters" / "shots01_bad.py").write_text(
        "def _boxless_portrait(): pass\n"
        "class S01Bad:\n"
        "    def construct(self):\n"
        "        _boxless_portrait()\n"
        "        framed_portrait_clean('speaker.png', height=4.14)\n",
        encoding="utf-8",
    )
    res_warn = qc_local.audit_portraits(repo_root=root, strict_shot_layout=False)
    assert res_warn["ok"] is True and len(res_warn.get("warnings", [])) >= 3
    res_default_strict = qc_local.audit_portraits(repo_root=root)
    assert res_default_strict["ok"] is False
    joined = "\n".join(res_default_strict["violations"])
    assert "_boxless_portrait" in joined and "height=4.14" in joined


@pytest.mark.requires_pil
def test_image_bomb_120mp_cap_in_media_selector_and_brand_assets(tmp_path):
    """Verify 120 MP decompression-bomb cap in media_selector and brand_assets."""
    import zlib

    def _make_fake_png_header(w: int, h: int) -> bytes:
        ihdr = struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)
        crc = zlib.crc32(b"IHDR" + ihdr) & 0xFFFFFFFF
        return (
            b"\x89PNG\r\n\x1a\n"
            + struct.pack(">I", 13)
            + b"IHDR"
            + ihdr
            + struct.pack(">I", crc)
            + b"\x00\x00\x00\x00IEND\xaeB`\x82"
        )

    for dims in ((12000, 12000), (14000, 14000)):
        with pytest.raises(ValueError):
            media_selector.decode_validated_image_bytes(_make_fake_png_header(*dims))
    bomb_png = tmp_path / "logo_nobg.png"
    bomb_png.write_bytes(_make_fake_png_header(12000, 12000))
    for name in (
        "logo_master_4096.png",
        "banner_youtube_2560x1440.png",
        "banner_facebook_1640x924.png",
        "logo_avatar_1080.png",
    ):
        (tmp_path / name).write_bytes(_make_fake_png_header(12000, 12000))
    with pytest.raises(ValueError):
        brand_assets.brand_audit_png_masters_and_downscale(tmp_path)


def test_ttml_encoding_font_portability_and_raw_image_open_ast_guard(tmp_path, monkeypatch, live_static_ast_audit):
    """Pure-Python headless checks: BOM-aware TTML DTD/NUL guard, portable Kufi font resolution, and raw Image.open AST
    guard.
    """
    valid_ttml = (
        '<tt xmlns="http://www.w3.org/ns/ttml" xmlns:tts="http://www.w3.org/ns/ttml#styling" '
        'xml:lang="en"><body><div><p begin="00:00:00.000" end="00:00:02.000" tts:backgroundColor="#000000" '
        'tts:unicodeBidi="normal">Valid cue</p></div></body></tt>'
    )
    assert qc_local.validate_ttml_xml(valid_ttml.encode("utf-8"))["ok"] is True
    assert qc_local.validate_ttml_xml(valid_ttml.encode("utf-16"))["ok"] is True
    dtd_xml = (
        '<!DOCTYPE tt [<!ENTITY xxe "pwn">]>'
        '<tt xmlns="http://www.w3.org/ns/ttml"><body><div><p>&xxe;</p></div></body></tt>'
    )
    for enc in ("utf-8", "utf-16", "utf-16-le", "utf-16-be", "utf-32"):
        res = qc_local.validate_ttml_xml(dtd_xml.encode(enc))
        assert res["ok"] is False, f"Expected DTD rejection for {enc}: {res}"
    assert qc_local.validate_ttml_xml(b"<tt>\x00</tt>")["ok"] is False
    fdir = tmp_path / "fonts"
    fdir.mkdir()
    bold_f = fdir / "NotoKufiArabic-Bold.ttf"
    xbold_f = fdir / "NotoKufiArabic-ExtraBold.ttf"
    bold_f.write_bytes(b"TTF")
    xbold_f.write_bytes(b"TTF")
    from components import arabic as arabic_mod

    arabic_mod.resolve_kufi_font_path.cache_clear()
    monkeypatch.setenv("NOTO_KUFI_FONT_PATH", str(bold_f))
    assert brand_assets._brand_find_kufi_font("Bold") == bold_f
    monkeypatch.delenv("NOTO_KUFI_FONT_PATH", raising=False)
    monkeypatch.setenv("NOTO_KUFI_FONT_DIR", str(fdir))
    arabic_mod.resolve_kufi_font_path.cache_clear()
    assert brand_assets._brand_find_kufi_font("Bold") == bold_f
    assert brand_assets._brand_find_kufi_font("ExtraBold") == xbold_f
    arabic_mod.resolve_kufi_font_path.cache_clear()
    repo_ast = live_static_ast_audit
    assert not any("raw Image.open" in v for v in repo_ast["violations"])
    fake_repo = tmp_path / "fake_repo"
    (fake_repo / "pipeline").mkdir(parents=True)
    (fake_repo / "pipeline" / "bad_open.py").write_text(
        "from PIL import Image\ndef f(p):\n    return Image.open(p)\n", encoding="utf-8"
    )
    bad_ast = qc_local.audit_static_scene_and_rtl_ast(repo_root=fake_repo)
    assert bad_ast["ok"] is False and any("raw Image.open() bypasses 120 MP cap" in v for v in bad_ast["violations"])


@pytest.mark.requires_pil
def test_single_pass_ast_git_batch_portrait_parity_and_logo_cache(tmp_path, monkeypatch, repo_ast_cache, write_files):
    """Verify single-pass AST scan, zero per-clip git log -n 1, portrait Pillow fallback parity, and content-hashed logo
    cache.
    """
    from PIL import Image

    parse_calls, orig_parse = [], ast.parse
    fake_repo = tmp_path / "ast_repo"
    write_files(
        {
            "videos/iraq-digital-govt/chapters/shots01_demo.py": "class S01(BaseShotScene):\n    x = 1\n",
            "pipeline/mod.py": "def ok():\n    return 1\n",
        },
        root=fake_repo,
    )
    monkeypatch.setattr(ast, "parse", lambda src, *a, **kw: (parse_calls.append("x"), orig_parse(src, *a, **kw))[1])
    ast_res = qc_local.audit_static_scene_and_rtl_ast(repo_root=fake_repo)
    assert len(parse_calls) == 2 and not any("bypass" in v for v in ast_res["violations"])
    assert _scan_chapter_ast(orig_parse("x = 1\n"), "a.py", is_chapter=False) == []
    monkeypatch.setattr(ast, "parse", orig_parse)
    git_cmds, orig_run = [], qc_local._common_run_subprocess
    monkeypatch.setattr(
        qc_local,
        "_common_run_subprocess",
        lambda cmd, *a, **kw: (git_cmds.append(list(cmd)), orig_run(cmd, *a, **kw))[1],
    )
    qc_local.check_clip_freshness(repo_root=REPO_ROOT)
    assert not any(c[:4] == ["git", "log", "-n", "1"] for c in git_cmds)
    img = Image.new("RGB", (120, 120), (14, 17, 23))
    for y in range(25, 95):
        for x in range(35, 85):
            img.putpixel((x, y), (185, 130, 100))
    kw = dict(
        max_cutout_halo_score=2.0, max_backdrop_chroma_std=18.0, min_face_height_ratio=0.18, max_face_height_ratio=0.72
    )
    assert qc_local._portrait_audit_halo_backdrop_and_framing(
        img, "demo.jpg", **kw
    ) == qc_local._portrait_audit_halo_backdrop_and_framing(img, "demo.jpg", **kw)
    icons_tree = repo_ast_cache.get_tree(REPO_ROOT / "components" / "icons.py")
    icons_names = repo_ast_cache.names_used(icons_tree)
    assert not ({"_MTIME_TOLERANCE_SEC", "LOGO_BACK_ARC_PNG", "LOGO_EMBLEM_FRONT_PNG"} & icons_names)
    assert "sha256" in repo_ast_cache.call_names(icons_tree)


@pytest.mark.requires_manim
@pytest.mark.requires_pil
def test_logo_layer_cache_content_hash_invalidation(tmp_path, monkeypatch, make_fake_svg_rasterizer):
    """Verify rasterize_logo_layers invalidates on 0-byte cache, render_size change, or modified SVG bytes."""
    from components import icons as icons_mod

    svg_a = tmp_path / "logo_a.svg"
    svg_a.write_text(
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100"><circle cx="50" cy="50" r="40"/></svg>',
        encoding="utf-8",
    )
    cache_dir = tmp_path / "cache"
    monkeypatch.setattr(icons_mod, "LOGO_SVG", svg_a)
    monkeypatch.setattr(icons_mod, "LOGO_CACHE_DIR", cache_dir)
    monkeypatch.setattr(icons_mod, "split_logo_svg_layers", lambda s: (s, s, s, s))
    render_calls = {"n": 0}
    monkeypatch.setattr(
        icons_mod,
        "_rasterize_svg_to_png",
        make_fake_svg_rasterizer(fill=(0, 0, 0, 0), center_pixel=(255, 255, 255, 255), counter=render_calls),
    )
    monkeypatch.setattr(icons_mod, "_LOGO_RENDER_SIZE", 128)
    monkeypatch.setattr(icons_mod, "_LOGO_SAT_RENDER_SIZE", 64)
    layer_keys = ("back_arc", "emblem_core", "front_arc", "satellite")
    r1 = icons_mod.rasterize_logo_layers()
    assert r1 is not None and render_calls["n"] == 5
    assert all(r1[k].is_file() and r1[k].stat().st_size > 0 for k in layer_keys)
    assert icons_mod.rasterize_logo_layers() == r1 and render_calls["n"] == 5
    r1["front_arc"].write_bytes(b"")
    icons_mod.rasterize_logo_layers()
    assert render_calls["n"] == 10
    monkeypatch.setattr(icons_mod, "_LOGO_RENDER_SIZE", 256)
    r2 = icons_mod.rasterize_logo_layers()
    assert (
        r2 is not None
        and r2["emblem_core"] != r1["emblem_core"]
        and r2["front_arc"] != r1["front_arc"]
        and render_calls["n"] == 15
    )
    svg_a.write_text(
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100"><rect width="80" height="80"/></svg>',
        encoding="utf-8",
    )
    r3 = icons_mod.rasterize_logo_layers()
    assert (
        r3 is not None
        and r3["emblem_core"] != r2["emblem_core"]
        and r3["front_arc"] != r2["front_arc"]
        and render_calls["n"] == 20
    )


def test_color_transfer_qc_and_media_hydration_domain_coverage_parity(tmp_path, write_files, write_json):
    """Verify qc_local color_transfer projection, hydration_status/require_hydrated, domain allowlist, and themes
    parity.
    """
    from pipeline import common

    assert (
        common.project_export_profile(common.CANONICAL_EXPORT_PROFILES["youtube-8k60"], view="qc_local")[
            "color_transfer"
        ]
        == "bt709"
    )
    assert qc_local.inspect_color_management_readiness()["ok"] is True
    fake_root = tmp_path / "media_repo"
    (fake_root / "assets" / "real" / "ch01").mkdir(parents=True)
    ep_dir = fake_root / "videos" / "iraq-digital-govt"
    write_files({"videos/iraq-digital-govt/chapters/shots01_demo.py": 'P = "ch01/plate_a.jpg"\n'}, root=fake_root)
    write_json(
        fake_root / "assets" / "image-source-domains.json",
        {"domains": [{"host": "upload.wikimedia.org", "commercial_safe": True}]},
    )
    write_json(ep_dir / "media_themes.json", {"plate_a": ["q", "ctx", "cat", [1, 2, 3], False]})
    entry = {
        "path": "ch01/plate_a.jpg",
        "source_url": "https://upload.wikimedia.org/wikipedia/commons/a/a1/Baghdad_Skyline_PlateA.jpg",
        "source_width": 4096,
        "source_height": 2304,
        "native_4k_ok": True,
        "native_8k_ok": False,
        "screening_passed": True,
        "license": "CC BY 4.0",
        "query": "Baghdad skyline",
        "attribution": "Wikimedia Commons CC BY 4.0",
        "context_ar": "بغداد",
    }
    mpath = write_json(fake_root / "assets" / "media_manifest.json", [entry])
    unhyd = qc_local.check_media_manifest_native_resolution(mpath, repo_root=fake_root, require_hydrated=False)
    assert unhyd["ok"] is True and unhyd["hydration_status"] == "unhydrated" and unhyd["missing_local_count"] == 1
    assert_audit_violations(
        qc_local.check_media_manifest_native_resolution(mpath, repo_root=fake_root, require_hydrated=True), "unhydrated"
    )
    (fake_root / "assets" / "real" / "ch01" / "plate_a.jpg").write_bytes(b"img")
    hyd = qc_local.check_media_manifest_native_resolution(mpath, repo_root=fake_root, require_hydrated=True)
    assert hyd["ok"] is True and hyd["hydration_status"] == "hydrated" and hyd["missing_local_count"] == 0
    write_json(mpath, [dict(entry, source_url="https://untrusted.example.com/a.jpg")])
    assert_audit_violations(qc_local.check_media_manifest_native_resolution(mpath, repo_root=fake_root), "allowlist")
    write_json(mpath, [entry])
    write_json(ep_dir / "media_themes.json", {"orphan_key": ["q", "ctx", "cat", [1, 2, 3], False]})
    assert_audit_violations(
        qc_local.check_media_manifest_native_resolution(mpath, repo_root=fake_root, episode="iraq-digital-govt"),
        "orphaned",
    )


def test_youtube_quoted_tags_and_internal_path_kit_guards(tmp_path: Path, repo_ast_cache):
    """Verify YouTube quoted tag length > 500 is rejected even when raw <= 500, and validate_kit rejects plan/مصادر.md.
    """
    from pipeline import localization_and_publish as lap

    # 25 multi-word tags of length 18 => raw = 25*18 + 24*2 = 498 <= 500, quoted = 25*20 + 24 = 524 > 500
    multi_word_tags = ", ".join(f"tagword{i:02d} secondxx" for i in range(25))
    assert len(multi_word_tags) <= 500
    violations = lap.validate_youtube_upload_limits(tags=multi_word_tags)
    assert any("quoted length" in v for v in violations)
    ep_dir = REPO_ROOT / "videos" / "iraq-digital-govt"
    cadence_copy = tmp_path / "analytics_cadence.json"
    cadence_text = repo_ast_cache.get_text(ep_dir / "analytics_cadence.json")
    cadence_copy.write_text(cadence_text.replace("pinned comment", "plan/مصادر.md"), encoding="utf-8")
    kit_res = lap.validate_kit(cadence_path=cadence_copy, engagement_path=ep_dir / "engagement_kit.md")
    assert kit_res["passed"] is False
    assert any("plan/مصادر.md" in e for e in kit_res["errors"])


def test_sources_lint_unregistered_url_and_pending_qa_leak(live_sources_payloads, run_sources_lint):
    """Verify sources_tool.cmd_lint rejects unregistered metadata URLs, backticked URLs, and QA leaks in pending
    citations.
    """
    cat = live_sources_payloads.catalog_copy()
    for src in cat["sources"]:
        if src["domain"] == "nabd.com":
            for cit in src["citations"]:
                if cit["status"] == "single_source_pending":
                    cit["claim_ar"] = "فحص آلي على script-round36.txt (SHA-256 مطابق)"
    meta_text = live_sources_payloads.metadata_seo_text
    bad_meta = meta_text.replace("https://stripe.com/global", "https://example.org/unregistered-source-page", 1)
    rc_unreg, out_unreg = run_sources_lint("unreg_and_qa_leak", cat, meta_text=bad_meta)
    assert rc_unreg == 1
    assert "unregistered" in out_unreg.lower() or "not found" in out_unreg.lower()
    bad_backtick_meta = meta_text.replace("https://stripe.com/global", "`https://stripe.com/global`", 1)
    rc_bt, _out_bt = run_sources_lint(
        "backticked_url", live_sources_payloads.catalog_copy(), meta_text=bad_backtick_meta
    )
    assert rc_bt == 1


def test_qc_local_facts_caveats_and_editorial_brand_guards(
    tmp_path: Path, write_files, write_json, live_episode_facts_audit, live_editorial_bidi_audit, repo_ast_cache
):
    """Positive rejection of hardcoded facts/caveat drift and forbidden brand names + zero live violations."""
    syn_ep = tmp_path / "videos" / "syn-facts"
    write_files(
        {
            "chapters/shots01_bad_facts.py": (
                "from episode_facts import GTMI_IRAQ_SCORE\n"
                "class S05Gtmi:\n    def construct(self):\n"
                "        a = ('السعودية', 99.64, '99.64', 'الأردن', 91.40, '91.40')\n"
                "class S21bDinarConversion:\n    def construct(self):\n"
                "        eq = rtl_row(bignum('5.6'), ar('÷'), bignum('1,510'))\n"
                "class S31Rate:\n    def construct(self):\n        r = ar('سعر المركزي 1,310 دينار')\n"
                "class S68Merged2015:\n    def construct(self):\n        h = ar('دمج 2015 بالتعليم العالي')\n"
                "        s = ar('إلغاء الوزارة 2016')\n"
                "class S77AppBreaks:\n    def construct(self):\n        m1 = ar('31% توقف الرفع')\n"
                "        m2 = ar('28% تأهيل محدود')\n"
                "class S92bDataGovernance:\n    def construct(self):\n        c = ar('اللجنة العليا لحوكمة البيانات')\n"
            )
        },
        root=syn_ep,
    )
    assert_audit_violations(
        qc_local.check_episode_facts_caveats(syn_ep, repo_root=tmp_path),
        "GTMI_SAUDI_SCORE",
        "GTMI_JORDAN_SCORE",
        "non-commutative division ('÷') inside rtl_row",
        "CBI_OFFICIAL_RATE_2025_AR",
        "SCIENCE_MERGER_YEAR_AR",
        "unsourced percentage literal '31%'",
        "unsourced percentage literal '28%'",
        "DATA_GOVERNANCE_COMMITTEE_AR",
    )
    assert live_episode_facts_audit["ok"] is True and live_episode_facts_audit["violations"] == []
    syn_ed = tmp_path / "videos" / "syn-brand"
    ep_manifest = repo_ast_cache.get_json(REPO_ROOT / "videos" / "iraq-digital-govt" / "episode.json")
    write_json(
        syn_ed / "episode.json",
        {
            "slug": "syn-brand",
            "episode_id": "syn-brand",
            "title_ar": "حلقة اختبار",
            "editorial_rules": ep_manifest["editorial_rules"],
        },
    )
    write_files(
        {
            "chapters/shots01_brand.py": (
                'class S01Brand(ShotScene):\n    A = "تطبيق IraqPass وشركة كوميرس البريطانية"\n'
            ),
            "script.txt": "إطلاق تطبيق IraqPass ومذكرة كوميرسيس\n",
            "captions/captions.ar.srt": "1\n00:00:00,000 --> 00:00:02,000\nIraqPass مع كوميرس\n",
        },
        root=syn_ed,
    )
    assert_audit_violations(
        qc_local.audit_episode_editorial_and_bidi_hygiene(episode_dir=syn_ed, repo_root=tmp_path),
        "English 'IraqPass' forbidden on screen",
        "Arabic Commercis transliteration forbidden",
        "shots01_brand.py",
        "script.txt",
        "captions.ar.srt",
    )
    syn_ok = tmp_path / "videos" / "syn-brand-ok"
    write_files({"chapters/shots01_ok.py": 'class S01Ok(ShotScene):\n    A = "تطبيق عراق باس"\n'}, root=syn_ok)
    ok_brand = qc_local.audit_episode_editorial_and_bidi_hygiene(episode_dir=syn_ok, repo_root=tmp_path)
    assert ok_brand["ok"] is True and ok_brand["violations"] == []
    assert live_editorial_bidi_audit["ok"] is True and live_editorial_bidi_audit["violations"] == []


def test_qc_local_ast_typography_and_wcag30_guards(
    tmp_path: Path, write_files, live_static_ast_audit, live_wcag_30_audit
):
    """AST typography/bignum/Circle/orphan-mobject guards + WCAG 2.2 AA/AAA and WCAG 3.0 APCA compliance."""
    bad_ast_src = (
        "class S99Bad(ShotScene):\n"
        "    def construct(self):\n"
        "        n1 = bignum('2.4–2.6', size=48)\n        n2 = shot_bignum('4–5', size=48)\n"
        "        n3 = bignum('+25', size=48)\n        n4 = bignum('+1.8', size=48)\n"
        "        n5 = bignum('<5%', size=48)\n        n6 = bignum('10-20%', size=48)\n"
        "        hdr = card(title_size=46, sub_size=38, sub_weight='BOLD')\n"
        "        short_p = ar_paragraph('تكامل وتوحيد المنصات', max_width=4.4, size=28, max_lines=2, weight='BOLD')\n"
        "        ring = Circle(radius=0.5)\n        ic = load_icon('bank')\n        circled = VGroup(ring, ic)\n"
        "        stall_dot = Dot(radius=0.06)\n        stall_dot.move_to(ORIGIN)\n"
        "        self.cine(n1, n2, n3, n4, n5, n6, hdr, short_p, circled)\n"
    )
    jd = "\n".join(_scan_chapter_ast(ast.parse(bad_ast_src), "shots99_bad.py", is_chapter=True))
    for tok in (
        "'2.4–2.6'",
        "'4–5'",
        "'+25'",
        "'+1.8'",
        "'<5%'",
        "'10-20%'",
        "exceeds <= 2/3",
        "sub_weight='BOLD'",
        "uses BOLD on secondary",
        "ar_paragraph(..., max_lines=2)",
        "icon/logo wrapped inside Circle",
        "stall_dot",
    ):
        assert tok in jd, f"Missing expected AST violation {tok!r} in:\n{jd}"
    ok_para_src = (
        "p_long = ar_paragraph('هذه فقرة عربية طويلة تتجاوز خمس كلمات بوضوح تام', max_width=6.0, size=SIZE.body, "
        "max_lines=2)\n"
        "p_single = ar_paragraph('عنوان قصير', max_width=6.0, size=SIZE.body, max_lines=1)\n"
        "hdr_ok = card(title_size=SIZE.card_title, sub_size=SIZE.body, sub_weight='Regular')\n"
    )
    assert _scan_chapter_ast(ast.parse(ok_para_src), "shots99_ok.py", is_chapter=True) == []
    syn_ast_ep = tmp_path / "videos" / "syn-ast"
    write_files({"chapters/shots01_bad.py": bad_ast_src}, root=syn_ast_ep)
    assert_audit_violations(
        qc_local.audit_static_scene_and_rtl_ast(episode_dir=syn_ast_ep, repo_root=tmp_path),
        "stall_dot",
        "Circle",
        "2.4–2.6",
    )
    assert live_static_ast_audit["ok"] is True and live_static_ast_audit["violations"] == []
    w30 = live_wcag_30_audit
    assert w30["ok"] is True and w30["violations"] == []
    assert w30["wcag_2_2_aa_pairs"] >= 40 and w30["wcag_2_2_aaa_pairs"] >= 80 and w30["apca_pairs"] >= 40
    assert "WCAG 2.2 AA" in w30["detail"] and "AAA typography" in w30["detail"] and "WCAG 3.0 APCA" in w30["detail"]


def test_freshness_graph_dependency_invalidation(tmp_path: Path, write_files):
    """Pure-Python: verify freshness dependencies (brand, people, manifest, helpers, facts, multi-comp,
    advisory/excluded).
    """
    ep_dir = tmp_path / "videos" / "demo"
    min_png = (
        b"\x89PNG\r\n\x1a\n"
        + struct.pack(">I", 13)
        + b"IHDR"
        + struct.pack(">IIBBBBB", 1280, 720, 8, 2, 0, 0, 0)
        + b"\x00\x00\x00\x00"
    )
    deps_map = {
        "assets/brand/logo_nobg.png": min_png,
        "assets/brand/logo_nobg.svg": "<svg/>",
        "assets/people/portrait.jpg": b"jpg",
        "assets/media_manifest.json": "{}",
        "videos/demo/chapters/_helpers.py": "X = 1\n",
        "videos/demo/episode_facts.py": "FACT = 1\n",
        "videos/demo/chapters/shots01_demo.py": "class S01Demo:\n    pass\n",
        "components/tokens.py": "T = 1\n",
        "components/cards.py": "C = 1\n",
        "components/layout.py": "L = 1\n",
        "components/sync.py": "S = 1\n",
    }
    write_files({**deps_map, "videos/demo/clips/ch01_S01Demo.png": min_png}, root=tmp_path)
    base_t = 1_700_000_000.0
    for rel in deps_map:
        os.utime(tmp_path / rel, (base_t, base_t))
    os.utime(ep_dir / "clips" / "ch01_S01Demo.png", (base_t + 200.0, base_t + 200.0))
    assert qc_local.check_clip_freshness(episode_dir=ep_dir, repo_root=tmp_path, mtime_slack_s=10.0)["ok"] is True
    for rel in (
        "assets/brand/logo_nobg.png",
        "assets/brand/logo_nobg.svg",
        "assets/people/portrait.jpg",
        "assets/media_manifest.json",
        "videos/demo/chapters/_helpers.py",
        "videos/demo/episode_facts.py",
    ):
        dep = tmp_path / rel
        os.utime(dep, (base_t + 400.0, base_t + 400.0))
        assert_audit_violations(
            qc_local.check_clip_freshness(episode_dir=ep_dir, repo_root=tmp_path, mtime_slack_s=10.0), dep.name
        )
        os.utime(dep, (base_t, base_t))
    for rel, dt in (("components/tokens.py", 400.0), ("components/cards.py", 500.0)):
        os.utime(tmp_path / rel, (base_t + dt, base_t + dt))
    assert_audit_violations(
        qc_local.check_clip_freshness(episode_dir=ep_dir, repo_root=tmp_path, mtime_slack_s=10.0),
        "components/tokens.py",
        "components/cards.py",
    )
    for rel in ("components/tokens.py", "components/cards.py"):
        os.utime(tmp_path / rel, (base_t, base_t))
    for rel in ("components/layout.py", "components/sync.py"):
        os.utime(tmp_path / rel, (base_t + 400.0, base_t + 400.0))
    adv = qc_local.check_clip_freshness(episode_dir=ep_dir, repo_root=tmp_path, mtime_slack_s=10.0)
    assert adv["ok"] is True and adv["warnings"] == []


@pytest.mark.requires_pil
def test_logo_palette_drift_guard_rejects_legacy_emerald(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    """Logo palette drift guard catches legacy emerald watermark in freshness and visual QC."""
    from PIL import Image as pil_image, ImageDraw as pil_draw

    root = tmp_path
    ep_dir = root / "videos" / "demo"
    ch_dir, clips_dir, brand_dir = ep_dir / "chapters", ep_dir / "clips", root / "assets" / "brand"
    for d in (ch_dir, clips_dir, brand_dir):
        d.mkdir(parents=True)
    ref_logo = brand_dir / "logo_nobg.png"
    ref_im = pil_image.new("RGBA", (100, 100), (0, 0, 0, 0))
    ref_draw = pil_draw.Draw(ref_im)
    ref_draw.rectangle((10, 10, 80, 80), fill=(77, 166, 255, 255))
    ref_draw.rectangle((80, 10, 92, 30), fill=(255, 209, 102, 255))
    ref_im.save(ref_logo)
    ch01_py = ch_dir / "shots01_demo.py"
    ch01_py.write_text("class S01Demo:\n    pass\n", encoding="utf-8")
    clip_path = clips_dir / "ch01_S01Demo.png"
    im = pil_image.new("RGB", (1280, 720), (18, 0, 43))
    pil_draw.Draw(im).rectangle((20, 20, 70, 70), fill=(16, 185, 129))
    im.save(clip_path)
    base_t = 1_700_000_000.0
    for p in (ref_logo, ch01_py):
        os.utime(p, (base_t, base_t))
    os.utime(clip_path, (base_t + 600.0, base_t + 600.0))
    drift = qc_local.check_clip_freshness(episode_dir=ep_dir, repo_root=root, mtime_slack_s=10.0)
    assert drift["ok"] is False and any("palette drift" in v and "legacy emerald" in v for v in drift["violations"])
    with pil_image.open(clip_path) as drift_im:
        vqc_drift = qc_local._evaluate_png_visual_qc(
            drift_im, clip_path, check_logo_palette=True, logo_reference_path=ref_logo
        )
    assert vqc_drift["ok"] is False and any("palette drift" in v for v in vqc_drift["violations"])
    with pil_image.open(clip_path) as bad_im:
        pal_np = qc_local._evaluate_top_left_logo_palette(bad_im, logo_reference_path=ref_logo)
    assert pal_np is not None and pal_np["ok"] is False and any("legacy emerald" in r for r in pal_np["reasons"])


@pytest.mark.requires_pil
@pytest.mark.requires_numpy
def test_visual_qc_metrics_pil_blank_frame_baseline(np_mod):
    """_compute_visual_qc_metrics_numpy returns zero tonal_std and max_cell_fg on a solid frame."""
    from PIL import Image as pil_image

    im = pil_image.new("RGB", (160, 90), (18, 0, 43))
    arr = np_mod.asarray(im, dtype=np_mod.float32)
    fg_fn, max_cell_fg, fg_bg_delta, tonal_std, min_cell_delta = qc_local._compute_visual_qc_metrics_numpy(
        np_mod,
        im,
        arr=arr,
        w=160,
        h=90,
        mx=16,
        my=9,
        cw=21,
        ch=18,
        bright_luma_threshold=140.0,
        color_peak_threshold=165.0,
        edge_threshold=28.0,
    )
    assert (
        callable(fg_fn) and max_cell_fg == 0.0 and fg_bg_delta is None and tonal_std == 0.0 and min_cell_delta is None
    )


def test_qc_cli_multi_subcommand_fstring_ast_and_color_trc(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, repo_ast_cache
):
    """Pure-Python: color_transfer=bt709, multi-subcommand CLI --score-json, f-string AST scan, and FrameLinter
    lint_error.
    """
    cm = qc_local.inspect_color_management_readiness()
    assert cm["ok"] is True
    for prof_name in ("youtube-8k60", "facebook-1080p60"):
        assert cm["profiles"][prof_name]["color_transfer"] == "bt709"
    score_out = tmp_path / "score.json"
    calls: list[str] = []
    monkeypatch.setattr(
        qc_local,
        "audit_clips_directory",
        lambda **_kw: (
            calls.append("clips")
            or {"ok": True, "status": "PASS", "violations": [], "visual_qc": {"ok": True, "violations": []}}
        ),
    )
    monkeypatch.setattr(
        qc_local, "check_clip_freshness", lambda **_kw: {"ok": True, "status": "PASS", "violations": []}
    )
    monkeypatch.setattr(qc_local, "format_clips_audit_report", lambda _r: "clips-ok")
    monkeypatch.setattr(
        qc_local,
        "check_live_delivery_readiness",
        lambda **_kw: calls.append("deliver") or {"ok": False, "status": "FAIL", "violations": ["x"]},
    )
    monkeypatch.setattr(qc_local, "format_live_delivery_report", lambda _r: "deliver-fail")
    with pytest.raises(SystemExit) as exc:
        qc_local.main(["--audit-clips", "--audit-deliver", "--score-json", str(score_out)])
    assert exc.value.code == 1 and calls == ["clips", "deliver"] and score_out.is_file()
    payload = json.loads(score_out.read_text(encoding="utf-8"))
    assert payload["ok"] is False and set(payload["subcommands"].keys()) == {"audit_clips", "audit_deliver"}
    syn_ep = tmp_path / "videos" / "syn-fstr"
    (syn_ep / "chapters").mkdir(parents=True)
    (syn_ep / "chapters" / "shots01_fstr.py").write_text(
        'class S01Fstr(ShotScene):\n    def construct(self):\n        x = 1\n'
        '        t = ar_title(f"نسبة الإنجاز {x} ٩٥%")\n        p = ar_title(f"%{x}")\n',
        encoding="utf-8",
    )
    fstr_res = qc_local.audit_static_scene_and_rtl_ast(episode_dir=syn_ep, repo_root=tmp_path)
    assert fstr_res["ok"] is False
    assert any("Eastern Arabic numerals" in v for v in fstr_res["violations"])
    assert any("broken numeric percentage unit" in v for v in fstr_res["violations"])
    assert "lint_error" in repo_ast_cache.string_constants(
        repo_ast_cache.get_tree(REPO_ROOT / "components" / "sync.py")
    )


@pytest.mark.requires_manim
@pytest.mark.requires_numpy
def test_frame_linter_structural_lint_error_and_clearance(monkeypatch: pytest.MonkeyPatch, make_fake_mobject):
    """Verify FrameLinter surfaces lint_error as structural violation, checks logo clearance, and uses bottom-10% band.
    """
    import components.sync as _sync_mod
    from components.sync import STRUCTURAL_VIOLATION_KINDS, FrameLinter

    assert "lint_error" in STRUCTURAL_VIOLATION_KINDS
    bad_t = make_fake_mobject(
        width=1.0,
        height=0.5,
        z_index=10,
        color="#FFFFFF",
        get_fill_color=lambda: "#FFFFFF",
        get_color=lambda: "#FFFFFF",
        get_fill_opacity=lambda: 1.0,
    )
    low_obs = make_fake_mobject(
        width=2.0,
        height=0.55,
        x=0.0,
        y=-3.575,
        z_index=10,
        get_fill_opacity=lambda: 1.0,
        get_stroke_opacity=lambda: 1.0,
    )
    intruder = make_fake_mobject(
        width=0.5,
        height=0.5,
        x=-5.25,
        y=3.25,
        z_index=10,
        get_fill_opacity=lambda: 1.0,
        get_stroke_opacity=lambda: 1.0,
    )
    broken_obs = make_fake_mobject(
        z_index=10, get_left=lambda: (_ for _ in ()).throw(RuntimeError("boom-caption-bounds"))
    )
    linter = FrameLinter()
    linter.mobjects = []
    recorded: list[tuple[str, str]] = []
    record = lambda kind, _mob, _label, detail, **_kw: recorded.append((kind, detail))
    monkeypatch.setattr(
        _sync_mod, "contrast_ratio", lambda *_a, **_kw: (_ for _ in ()).throw(RuntimeError("boom-text-contrast"))
    )
    linter._lint_text_mobjects(
        [bad_t],
        {id(bad_t): id(bad_t)},
        set(),
        eff_min_pt=12.0,
        min_opacity=0.2,
        check_contrast=True,
        check_caption_zone=False,
        caption_zone_y=None,
        base_bg="#12002B",
        photo_cache=[],
        shape_cache=[],
        cached_bbox=lambda _m: (-1.0, 1.0, -0.5, 0.5),
        record=record,
    )
    assert any(k == "lint_error" and "boom-text-contrast" in d for k, d in recorded)
    recorded.clear()
    linter._lint_caption_obstacles(
        [(broken_obs, id(broken_obs), set(), False)], set(), set(), caption_zone_y=None, record=record
    )
    assert any(k == "lint_error" and "boom-caption-bounds" in d for k, d in recorded)
    recorded.clear()
    linter._lint_caption_obstacles(
        [(low_obs, id(low_obs), set(), False)], set(), set(), caption_zone_y=None, record=record
    )
    assert any("bottom-10%" in d and "bottom-15%" not in d for _k, d in recorded)
    recorded.clear()
    linter._lint_logo_clearance([], [(intruder, id(intruder), set(), False)], record=record)
    assert any(k == "logo_clearance_collision" for k, _d in recorded)


def test_freshness_opt_out_and_emblems_manifest_digests(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    """Verify check_freshness=False opt-out and assets/emblems + media_manifest.json digest invalidation."""
    from pipeline import build_video

    ep_dir = tmp_path / "videos" / "ep"
    (ep_dir / "clips").mkdir(parents=True)
    monkeypatch.setattr(
        qc_local,
        "audit_clips_directory",
        lambda **_kw: {
            "ok": True,
            "checked_count": 0,
            "non_hd_files": [],
            "violations": [],
            "visual_qc": {"ok": True, "violations": []},
        },
    )
    monkeypatch.setattr(
        qc_local,
        "check_clip_freshness",
        lambda **_kw: (_ for _ in ()).throw(
            AssertionError("check_clip_freshness should not run when check_freshness=False")
        ),
    )
    cc_res = qc_local.check_clips_and_covers(episode_dir=ep_dir, repo_root=tmp_path, check_freshness=False)
    assert cc_res["ok"] is True and cc_res["freshness_audit"]["status"] == "SKIPPED_DISABLED"
    emb = tmp_path / "assets" / "emblems" / "modeg.png"
    emb.parent.mkdir(parents=True, exist_ok=True)
    emb.write_bytes(b"emblem-v1")
    manifest_p = tmp_path / "assets" / "media_manifest.json"
    manifest_p.write_text('[{"path": "ch01/a.jpg"}]', encoding="utf-8")
    chap_p = ep_dir / "chapters" / "shots01_intro.py"
    chap_p.parent.mkdir(parents=True, exist_ok=True)
    chap_p.write_text("class S01(ShotScene):\n    pass\n", encoding="utf-8")
    assert emb in {p for _, p, _, _ in build_video._iter_visual_asset_entries(tmp_path)}
    d0 = build_video._clip_source_digest(chap_p, tmp_path)
    emb.write_bytes(b"emblem-v2")
    d1 = build_video._clip_source_digest(chap_p, tmp_path)
    assert d1 != d0
    manifest_p.write_text('[{"path": "ch01/b.jpg"}]', encoding="utf-8")
    assert build_video._clip_source_digest(chap_p, tmp_path) != d1
    deps = qc_visual._freshness_collect_dependency_timestamps(
        ep_dir, tmp_path, [], lambda p: p.relative_to(tmp_path).as_posix()
    )
    strict_rels = {r for r, _ts, _git in deps["strict_deps_ts"]}
    assert "assets/emblems/modeg.png" in strict_rels and "assets/media_manifest.json" in strict_rels


def test_headless_smoke_and_manifest_disk_ocr_pil_fallback(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    """Verify headless FFmpeg opt-out in check_core_and_smoke and missing-PIL resilience in manifest OCR screening."""
    from pipeline import build_video, media_selector

    monkeypatch.setattr(
        qc_local,
        "_detect_headless_environment",
        lambda: {
            "headless": True,
            "has_ffmpeg": False,
            "has_ffprobe": False,
            "has_display": False,
            "missing_binaries": ["ffmpeg", "ffprobe"],
        },
    )
    monkeypatch.setattr(
        qc_local,
        "check_media_mastering_readiness",
        lambda **_kw: {
            "ok": False,
            "detail": "ffmpeg unavailable",
            "errors": ["ffmpeg unavailable: missing", "ffprobe unavailable: missing"],
        },
    )
    monkeypatch.setattr(build_video, "resolve_smoke_targets", lambda **_kw: [])
    cs_res = qc_local.check_core_and_smoke(repo_root=tmp_path)
    assert cs_res["ok"] is True and cs_res.get("environment_skipped") is True
    real_f = tmp_path / "assets" / "real" / "ch01" / "ok.jpg"
    real_f.parent.mkdir(parents=True, exist_ok=True)
    raw = b"\xff\xd8\xff\xe0" + b"\x00" * 64 + b"\xff\xd9"
    real_f.write_bytes(raw)
    mf = tmp_path / "m.json"
    mf.write_text(
        json.dumps(
            [
                {
                    "path": "ch01/ok.jpg",
                    "source_type": "remote",
                    "source_category": "wikimedia",
                    "source_domain": "upload.wikimedia.org",
                    "source_url": "https://upload.wikimedia.org/wikipedia/commons/a/a1/Clean.jpg",
                    "width": 7680,
                    "height": 4320,
                    "source_width": 7680,
                    "source_height": 4320,
                    "is_4k": True,
                    "is_8k": True,
                    "visual_verified": True,
                    "screening_schema_version": 8,
                    "vision_semantic_score": 0.90,
                    "ocr_summary": "clean (0 flags, text_density=0.02)",
                    "content_sha256": hashlib.sha256(raw).hexdigest(),
                    "subject_tag": "baghdad_architecture",
                }
            ]
        ),
        encoding="utf-8",
    )
    monkeypatch.setattr(
        media_selector,
        "screen_image_for_watermarks_and_logos",
        lambda *_a, **_kw: (_ for _ in ()).throw(ModuleNotFoundError("No module named 'PIL'", name="PIL")),
    )
    m_res = qc_local.check_media_manifest_native_resolution(
        manifest_path=mf, repo_root=tmp_path, require_provenance=True
    )
    assert m_res["ok"] is True and m_res["violations"] == []


def test_sources_registry_audit_leaks_stale_notes_and_multi_url_parity(live_sources_payloads, run_sources_lint):
    """Verify cmd_lint rejects audit-run phrasing, stale urlless_domain_notes, and missing curated URLs in مصادر.md."""
    import pipeline.sources_tool as st

    live_cat = live_sources_payloads.catalog
    live_cfg = live_sources_payloads.config
    # 1. Multi-URL parity: render_markdown emits all 25 curated URLs and deterministic multi-link rows
    rendered = st.render_markdown(live_cat)
    assert rendered == st.render_markdown(live_cat)
    for row in live_cfg["metadata_curated_specs"]:
        assert row[1] in rendered, f"Curated URL missing from rendered مصادر.md: {row[1]}"
    assert "[رابط 1](" in rendered and "[رابط 2](" in rendered
    # 2. Export audit leaks, Category B contradictions, stale urlless_domain_notes, and unencoded apostrophes
    cat_audit = live_sources_payloads.catalog_copy()
    next(s for s in cat_audit["sources"] if s["domain"] == "britannica.com")["proof_summary_ar"] = (
        "ادعاء لم يكن له مصدر مسجل بالسجل قبل هذا التشغيل"
    )
    next(s for s in cat_audit["sources"] if s["domain"] == "etihad-law.com")["proof_summary_ar"] = (
        "«سقفها التنظيمي تلاثة بالمية» بلا سند تنظيمي ظاهر"
    )
    next(s for s in cat_audit["sources"] if s["domain"] == "ultrasawt.com")["citations"][0]["claim_ar"] = (
        "دراسة الجدوى 133 صفحة وقضية 261/اتحادية/2026"
    )
    cat_b_cit = next(
        c for s in cat_audit["sources"] for c in s.get("citations", []) if c.get("status") == "unresolved_category_b"
    )
    cat_b_cit["claim_ar"] = "ادعاء قيد التدقيق بعد جولة ثالثة"
    cfg_combined = live_sources_payloads.config_copy()
    cfg_combined["urlless_domain_notes"]["cbi.iq"] = ["discovery_domain", "ملاحظة قديمة", []]
    cfg_combined["urlless_domain_notes"]["mof.gov.iq"] = ["discovery_domain", "ملاحظة قديمة", []]
    cfg_combined["metadata_curated_specs"][0][1] = "https://www.legal500.com/iraq's-regulation"
    rc_audit, out_audit = run_sources_lint("audit_and_cfg", cat_audit, cfg_obj=cfg_combined)
    assert rc_audit == 1 and "audit-run log phrase" in out_audit and "unresolved_category_b" in out_audit
    assert "raw audit status verdict" in out_audit and "item-147 (133-page feasibility study)" in out_audit
    assert "category-b case 261 phrasing" in out_audit and "مصادر.md:" in out_audit
    assert "stale urlless_domain_notes entry for already-verified domain: cbi.iq" in out_audit
    assert "stale urlless_domain_notes entry for URL-bearing domain: mof.gov.iq" in out_audit
    assert "URL contains unencoded apostrophe" in out_audit
    # 3. Curated URL missing from مصادر.md is rejected
    missing_url = live_cfg["metadata_curated_specs"][0][1]
    rc_miss, out_miss = run_sources_lint(
        "missing",
        live_sources_payloads.catalog_copy(),
        md_text=rendered.replace(missing_url, "https://example.invalid/removed"),
    )
    assert rc_miss == 1 and f"curated source URL missing from مصادر.md: {missing_url}" in out_miss


@pytest.mark.requires_pil
def test_manifest_coherence_panorama_vintage_query_parity_and_ocr_error_guards(tmp_path: Path, monkeypatch, write_json):
    """Verify panorama, vintage hardware, foreign landmark, theme query parity, and non-silent OCR error guards."""
    from PIL import Image as pil_image

    for query, cand, reason in (
        (
            "modern ministerial conference boardroom table",
            {
                "title": "NOIRLab HQ Conference Room 360 Panorama",
                "url": "https://upload.wikimedia.org/wikipedia/commons/a/a1/Room_360.jpg",
                "width": 12832,
                "height": 6416,
                "license": "CC BY 4.0",
            },
            "equirectangular_panorama",
        ),
        (
            "modern cloud datacenter server racks aisle",
            {
                "title": "Goldstar IDE Plus V3 005 solder side",
                "url": "https://upload.wikimedia.org/wikipedia/commons/a/a2/Goldstar_IDE_Plus_V3_005_solder_side.jpg",
                "width": 10630,
                "height": 6500,
                "license": "CC BY 4.0",
            },
            "vintage_hardware_mismatch",
        ),
        (
            "Central Bank of Iraq tower Baghdad architecture",
            {
                "title": "Mainzerhofstrasse 10 Erfurt 2025",
                "url": "https://upload.wikimedia.org/wikipedia/commons/a/a3/Mainzerhof_Erfurt.jpg",
                "width": 8257,
                "height": 5504,
                "license": "CC BY 4.0",
            },
            "geographic_mismatch",
        ),
    ):
        ev = media_selector.score_candidate_relevance(query, cand)
        assert ev["accepted"] is False and reason in ev["rejection_reasons"]
    write_json(
        tmp_path / "videos" / "iraq-digital-govt" / "media_themes.json", {"p1": {"query": "Baghdad skyline canonical"}}
    )
    mpath = write_json(
        "m.json",
        [
            make_manifest_entry(
                path="p1.jpg",
                query="Baghdad skyline drifted",
                source_width=12800,
                source_height=6400,
                is_8k=True,
                source_url="https://upload.wikimedia.org/wikipedia/commons/a/a1/Hall_360_Panorama.jpg",
            ),
            make_manifest_entry(
                path="p2.jpg",
                query="cloud server rack datacenter",
                source_width=9248,
                source_height=6944,
                is_8k=True,
                source_url="https://upload.wikimedia.org/wikipedia/commons/a/a2/Goldstar_gs520_motherboard.jpg",
            ),
            make_manifest_entry(
                path="p3.jpg",
                query="Baghdad modern institutional architecture",
                source_width=8257,
                source_height=5504,
                is_8k=True,
                source_url="https://upload.wikimedia.org/wikipedia/commons/a/a3/Westhafen_Frankfurt.jpg",
            ),
        ],
    )
    assert_audit_violations(
        qc_local.check_media_manifest_native_resolution(
            manifest_path=mpath, repo_root=tmp_path, episode="iraq-digital-govt"
        ),
        "equirectangular/360 panorama",
        "vintage 1980s-90s hardware board",
        "foreign city/landmark mismatch",
        "media_themes.json query drift",
    )
    disk_img = tmp_path / "assets" / "real" / "err_plate.jpg"
    disk_img.parent.mkdir(parents=True, exist_ok=True)
    pil_image.new("RGB", (64, 36), (10, 20, 30)).save(disk_img, "JPEG")
    write_json(
        mpath,
        [make_manifest_entry(path="err_plate.jpg", content_sha256=hashlib.sha256(disk_img.read_bytes()).hexdigest())],
    )
    monkeypatch.setattr(
        media_selector,
        "screen_image_for_watermarks_and_logos",
        lambda _p: (_ for _ in ()).throw(RuntimeError("tesseract crashed")),
    )
    assert_audit_violations(
        qc_local.check_media_manifest_native_resolution(manifest_path=mpath, repo_root=tmp_path), "screening error"
    )


def test_security_manifest_url_ttml_encoding_and_scoped_image_open_guard(tmp_path: Path):
    """Unified manifest URL guard rejects userinfo, non-443 ports, and backslashes; TTML validator is
    canonical and encoding-safe; raw Image.open exemption is strictly line-scoped."""
    from pipeline import captions, localization_and_publish as lp

    # 1. Strict manifest URL security guard parity with media_selector.is_url_allowed
    allowed = {"upload.wikimedia.org"}
    for bad_url in (
        "https://user:pass@upload.wikimedia.org/a.jpg",
        "https://upload.wikimedia.org:8443/a.jpg",
        "https://upload.wikimedia.org\\evil.jpg",
    ):
        viols: list[str] = []
        media_selector._check_manifest_entry_allowlist_and_8k({"source_url": bad_url}, "e", allowed, viols)
        assert viols, f"Expected strict URL guard to reject {bad_url!r}"
    ok_viols: list[str] = []
    media_selector._check_manifest_entry_allowlist_and_8k(
        {"source_url": "https://upload.wikimedia.org/wikipedia/commons/a/a1/Ok.jpg"}, "e", allowed, ok_viols
    )
    assert not ok_viols
    # 2. Single canonical TTML 1.0 validator + encoding-safe validate_ttml_track (UTF-16 & malformed bytes)
    assert qc_local.validate_ttml_xml is captions.validate_ttml_xml
    utf16_ttml = tmp_path / "utf16.ttml"
    xml_body = (
        '<tt xmlns="http://www.w3.org/ns/ttml" '
        'xmlns:ttp="http://www.w3.org/ns/ttml#parameter" '
        'xmlns:tts="http://www.w3.org/ns/ttml#styling" '
        'ttp:timeBase="media" xml:lang="en">'
        '<head><styling><style xml:id="s1" tts:backgroundColor="rgba(10, 14, 24, 217)" tts:direction="ltr" '
        'tts:unicodeBidi="normal"/></styling></head>'
        '<body><div><p style="s1" begin="00:00:00.000" end="00:00:02.000">Hello</p></div></body></tt>'
    )
    utf16_ttml.write_bytes(xml_body.encode("utf-16"))
    assert lp.validate_ttml_track(utf16_ttml, expected_language="en", expected_direction="ltr") == []
    bad_enc = tmp_path / "bad_enc.ttml"
    bad_enc.write_bytes(b"\xff\xfe\x00")
    errs = lp.validate_ttml_track(bad_enc, expected_language="en", expected_direction="ltr")
    assert errs and any("invalid XML encoding" in e for e in errs)
    # 3. Line-scoped shots01_opening.py exemption catches raw Image.open on any other line
    fake_repo = tmp_path / "scoped_repo"
    ch = fake_repo / "videos" / "iraq-digital-govt" / "chapters" / "shots01_opening.py"
    ch.parent.mkdir(parents=True)
    ch.write_text("from PIL import Image\ndef bad():\n    return Image.open('x.png')\n", encoding="utf-8")
    ast_res = qc_local.audit_static_scene_and_rtl_ast(
        episode_dir=fake_repo / "videos" / "iraq-digital-govt", repo_root=fake_repo
    )
    assert ast_res["ok"] is False and any("120 MP cap" in v for v in ast_res["violations"])


def test_qc_main_gates_exit_on_live_audit_and_includes_live_audit_in_score_json(tmp_path: Path, monkeypatch):
    """Default qc_local.main() exits non-zero when live_audit fails and embeds live_audit in --score-json."""
    score_out = tmp_path / "score.json"
    monkeypatch.setattr(
        qc_local, "evaluate_quality_gate", lambda **_kw: {"score": 100, "passed": True, "categories": []}
    )
    monkeypatch.setattr(qc_local, "format_quality_score_report", lambda _r: "100/100")
    monkeypatch.setattr(
        qc_local,
        "check_live_delivery_readiness",
        lambda **_kw: {"ok": False, "violations": ["portraits: 6 layout violations"], "checks": {}},
    )
    monkeypatch.setattr(qc_local, "format_live_delivery_report", lambda _a: "LIVE FAIL")
    with pytest.raises(SystemExit) as exc_info:
        qc_local.main(["--score-json", str(score_out)])
    assert exc_info.value.code == 1
    written = json.loads(score_out.read_text(encoding="utf-8"))
    assert "live_audit" in written and written["live_audit"]["ok"] is False


def test_build_and_clip_caches_track_visual_assets_and_episode_deps(tmp_path: Path):
    """_shared_chapter_dep_files and _clip_source_digest track assets/brand, assets/people, assets/icons,
    episode_config.py, episode_facts.py, and chapters/_helpers.py."""
    from pipeline import build_video

    ep_dir = tmp_path / "videos" / "demo"
    (ep_dir / "chapters").mkdir(parents=True)
    ch_file = ep_dir / "chapters" / "shots01_intro.py"
    ch_file.write_text("class S01: pass\n", encoding="utf-8")
    helpers = ep_dir / "chapters" / "_helpers.py"
    helpers.write_text("H = 1\n", encoding="utf-8")
    ep_cfg = ep_dir / "episode_config.py"
    ep_cfg.write_text("CFG = 1\n", encoding="utf-8")
    ep_facts = ep_dir / "episode_facts.py"
    ep_facts.write_text("FACTS = 1\n", encoding="utf-8")
    brand_logo = tmp_path / "assets" / "brand" / "logo_nobg.png"
    brand_logo.parent.mkdir(parents=True)
    brand_logo.write_bytes(b"v1")
    portrait = tmp_path / "assets" / "people" / "p1.png"
    portrait.parent.mkdir(parents=True)
    portrait.write_bytes(b"p1")
    icon = tmp_path / "assets" / "icons" / "ic.svg"
    icon.parent.mkdir(parents=True)
    icon.write_text("<svg/>", encoding="utf-8")
    assert not hasattr(build_video, "_shared_chapter_dep_files")
    shared = set(build_video._shared_python_dep_files(tmp_path, ep_dir)) | {
        p for _, p, _, _ in build_video._iter_visual_asset_entries(tmp_path)
    }
    assert brand_logo in shared and portrait in shared and icon in shared
    d0 = build_video._clip_source_digest(ch_file, tmp_path)
    for target, new_content in (
        (brand_logo, b"v2"),
        (portrait, b"p2"),
        (icon, "<svg id='2'/>"),
        (helpers, "H = 2\n"),
        (ep_cfg, "CFG = 2\n"),
        (ep_facts, "FACTS = 2\n"),
    ):
        if isinstance(new_content, bytes):
            target.write_bytes(new_content)
        else:
            target.write_text(new_content, encoding="utf-8")
        d_new = build_video._clip_source_digest(ch_file, tmp_path)
        assert d_new != d0, f"Digest failed to invalidate on {target.name} change"
        d0 = d_new


def test_branding_size_caps_and_eclipsa_iamf_standard(tmp_path: Path, monkeypatch, make_png_bytes):
    """brand_assets enforces YouTube 6 MB banner and 4 MB avatar byte caps; Eclipsa IAMF uses v1.0.0 / v1.1.0."""
    from pipeline import audio_master, brand_assets

    assert brand_assets.YOUTUBE_BANNER_MAX_BYTES == 6 * 1024 * 1024
    assert brand_assets.YOUTUBE_AVATAR_MAX_BYTES == 4 * 1024 * 1024
    assert audio_master.ECLIPSA_AUDIO_STANDARD == "AOMedia IAMF v1.0.0 / v1.1.0"
    monkeypatch.setattr(
        audio_master,
        "detect_youtube_audio_codec_readiness",
        lambda **_kw: (_ for _ in ()).throw(FileNotFoundError("no ffmpeg")),
    )
    codec_rep = qc_local.inspect_audio_codec_readiness()
    assert codec_rep["eclipsa_audio_standard"] == "AOMedia IAMF v1.0.0 / v1.1.0"
    assert "v2.0.0" not in codec_rep["eclipsa_audio_standard"]
    # Oversized banner (> 6 MB) & avatar (> 4 MB) must fail brand_audit_png_masters_and_downscale (headless PNG IHDR
    # path)
    monkeypatch.setattr(brand_assets, "_brand_has_pil", lambda: False)
    cicp = bytes(brand_assets.BRAND_PNG_CICP_SRGB)
    (tmp_path / "logo_avatar_1080.png").write_bytes(
        make_png_bytes(1080, 1080, pad_bytes=4 * 1024 * 1024 + 1024, include_iccp=True, cicp=cicp, include_idat=False)
    )
    (tmp_path / "banner_youtube.png").write_bytes(
        make_png_bytes(2560, 1440, pad_bytes=6 * 1024 * 1024 + 1024, include_iccp=True, cicp=cicp, include_idat=False)
    )
    (tmp_path / "banner_facebook.png").write_bytes(
        make_png_bytes(1640, 924, pad_bytes=16, include_iccp=True, cicp=cicp, include_idat=False)
    )
    (tmp_path / "logo_nobg.png").write_bytes(
        make_png_bytes(1080, 1080, alpha=True, pad_bytes=16, include_iccp=True, cicp=cicp, include_idat=False)
    )
    res = brand_assets.brand_audit_png_masters_and_downscale(tmp_path)
    assert res["ok"] is False
    joined = "\n".join(res["violations"])
    assert "logo_avatar_1080.png" in joined and "4 MB" in joined
    assert "banner_youtube.png" in joined and "6 MB" in joined


def test_retention_pacing_tail_hold_and_beat_cluster_audits(tmp_path: Path, live_retention_pacing_audit):
    """check_retention_pacing validates real 14-chapter tail holds <= 8.0s and catches synthetic regressions."""
    # 1. Real repository passes with <= 8.0s tail hold across all 14 chapters
    res = live_retention_pacing_audit
    assert res["ok"] is True, f"Expected passing retention pacing, got: {res.get('violations')}"
    tail_holds = res["chapter_tail_holds"]
    assert len(tail_holds) == 14
    assert max(tail_holds.values()) <= 8.0
    # 2. Synthetic mis-ordered and overrunning .beat* cluster is caught by _audit_word_cues_beat_clusters
    bad_drivers = tmp_path / "drivers.py"
    bad_drivers.write_text(
        "CH01_WORD_CUES = [\n"
        "    ('s01.head', 'بداية', 0.0),\n"
        "    ('s01.beat2', 'ثاني', 1.0),\n"
        "    ('s01.beat1', 'أول', 1.2),\n"
        "    ('s01.beat3', 'ثالث', 3.5),\n"
        "    ('s02.head', 'التالي', 3.0),\n"
        "]\n",
        encoding="utf-8",
    )
    beat_checked, beat_viols = qc_delivery._audit_word_cues_beat_clusters(bad_drivers)
    assert beat_checked >= 1
    assert beat_viols, "Expected synthetic mis-ordered/overrunning beat cluster to produce violations"
    # 3. Tight max_tail_hold threshold on real repo flags chapters exceeding the threshold
    strict_res = qc_local.check_retention_pacing(max_tail_hold=1.0)
    assert strict_res["ok"] is False
    assert any("tail hold" in v.lower() for v in strict_res["violations"])


def test_qc_bidi_dynamic_percent_range_and_secondary_weight_gates(tmp_path: Path):
    """QC gates catch dynamic f-string percent-range reversals and heavy secondary weights while allowing BOLD titles.
    """
    # 1. Dynamic f-string percent-range reversal & leading-% ar_numeric_expr caught by editorial/bidi audit
    syn_ep = tmp_path / "videos" / "syn-bidi"
    (syn_ep / "chapters").mkdir(parents=True)
    (syn_ep / "chapters" / "shots01_bidi.py").write_text(
        "from components.arabic import ar_numeric_expr\n"
        "A = f\"العمولة {ar_numeric_expr('2.75%')} – {ar_numeric_expr('2%')}\"\n"
        'B = ar_numeric_expr("%2.75")\n',
        encoding="utf-8",
    )
    bidi_res = qc_local.audit_episode_editorial_and_bidi_hygiene(episode_dir=syn_ep, repo_root=tmp_path)
    assert bidi_res["ok"] is False
    j_bidi = "\n".join(bidi_res["violations"])
    assert "reversed dynamic percentage range" in j_bidi and "leading '%N'" in j_bidi
    # 2. Secondary label heavy weight gates flag body/strip/chart calls while allowing BOLD on ar_title
    bad_w_src = (
        "t = ar_title('عنوان رئيسي', size=48, weight='BOLD')\n"
        "p = ar_paragraph('شرح تفصيلي متوسط الطول في الشريحة', max_width=6.0, size=30)\n"
        "e = editorial_line('سطر تحريري', C.GOLD, weight='Bold')\n"
        "s = bottom_strip('خلاصة ختامية', C.TEAL, weight='Medium')\n"
        "b = progress_bar_rtl('تقدم', 0.5, label_weight='Bold')\n"
        "g = speedometer_gauge(42, 'العراق', label_weight='Medium')\n"
    )
    hits = _scan_chapter_ast(ast.parse(bad_w_src), "shots99_w.py", is_chapter=True)
    j_hits = "\n".join(hits)
    assert "ar_title" not in j_hits
    for tok in ("ar_paragraph(size=30)", "editorial_line", "bottom_strip", "progress_bar_rtl", "speedometer_gauge"):
        assert tok in j_hits, f"Expected weight violation for {tok!r} in:\n{j_hits}"


def test_perceptual_vmaf_auto_4k_ssimulacra2_rs_and_loudness_propagation(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, patch_attrs, write_files, make_ffprobe_payload
):
    """Verify resolution-aware auto VMAF 4K/8K selection, ssimulacra2_rs image subcommand, and loudness short-term/LRA
    propagation.
    """
    for args, expected in (
        (("auto",), ["vmaf_v0.6.1neg"]),
        (("auto", 1920, 1080), ["vmaf_v0.6.1neg"]),
        (("auto", 3840, 2160), ["vmaf_4k_v0.6.1"]),
        (("auto", 7680, 4320), ["vmaf_4k_v0.6.1"]),
        (("auto", 3840, 2160, True), ["vmaf_v0.6.1"]),
        (("auto", 7680, 4320, True), ["vmaf_v0.6.1"]),
        (("sdr_hd", 7680, 4320), ["vmaf_v0.6.1neg"]),
    ):
        assert (
            qc_local._resolve_vmaf_models(
                args[0],
                width=args[1] if len(args) > 1 else None,
                height=args[2] if len(args) > 2 else None,
                phone_model=args[3] if len(args) > 3 else False,
            )
            == expected
        )
    for bad in ("sdr_4k", "vmaf_4k_v0.6.1"):
        with pytest.raises(ValueError, match="phone"):
            qc_local._resolve_vmaf_models(bad, phone_model=True)
    write_files(
        {
            "dist.mp4": b"mp4",
            "ref.mp4": b"ref",
            "ref.png": b"\x89PNG\r\n\x1a\n" + b"\x00" * 16,
            "dist.png": b"\x89PNG\r\n\x1a\n" + b"\x00" * 16,
        }
    )
    dist_v, ref_v, img_a, img_b = (
        tmp_path / "dist.mp4",
        tmp_path / "ref.mp4",
        tmp_path / "ref.png",
        tmp_path / "dist.png",
    )
    captured_dims: dict[str, object] = {}

    def _spy_vmaf(_d, _r, **kw):
        captured_dims.update(kw)
        return {
            "available": False,
            "skipped": True,
            "ok": True,
            "score": None,
            "models": qc_local._resolve_vmaf_models(
                kw.get("model"),
                width=kw.get("width"),
                height=kw.get("height"),
                phone_model=bool(kw.get("phone_model", False)),
            ),
        }

    probe_8k = make_ffprobe_payload(7680, 4320, 186, 80_000_000, hevc=True)
    patch_attrs(
        qc_local,
        {
            "_probe_export_streams": lambda *_a, **_kw: {
                "streams": [probe_8k["streams"][0]],
                "format": {"duration": "2.0"},
            },
            "measure_video_vmaf": _spy_vmaf,
            "measure_video_xpsnr": lambda *_a, **_kw: {"available": False, "skipped": True, "ok": True},
            "_inspect_mp4": lambda *_a, **_kw: None,
        },
    )
    rep_8k = qc_local.inspect_export_media(
        dist_v,
        profile="youtube-8k60",
        reference_video=ref_v,
        check_keyframes=False,
        check_loudness=False,
        check_flash=False,
        check_c2pa=False,
    )
    assert (captured_dims["width"], captured_dims["height"]) == (7680, 4320) and rep_8k["vmaf"]["models"] == [
        "vmaf_4k_v0.6.1"
    ]
    # Cross-resolution: 1080p Facebook export against 4K reference selects vmaf_4k_v0.6.1 from reference dimensions
    probe_1080p = make_ffprobe_payload(1920, 1080, 42, 12_000_000, hevc=False)
    probe_4k_ref = make_ffprobe_payload(3840, 2160, 153, 45_000_000, hevc=True)
    captured_dims.clear()
    monkeypatch.setattr(
        qc_local,
        "_probe_export_streams",
        lambda path, **_kw: (
            {"streams": [probe_4k_ref["streams"][0]], "format": {"duration": "2.0"}}
            if Path(path) == ref_v
            else {"streams": [probe_1080p["streams"][0]], "format": {"duration": "2.0"}}
        ),
    )
    rep_cross = qc_local.inspect_export_media(
        dist_v,
        profile="facebook-1080p60",
        reference_video=ref_v,
        check_keyframes=False,
        check_loudness=False,
        check_flash=False,
        check_c2pa=False,
    )
    assert (captured_dims["width"], captured_dims["height"]) == (3840, 2160)
    assert rep_cross["vmaf"]["models"] == ["vmaf_4k_v0.6.1"]
    # Fallback to distorted dimensions when reference probe has no video dimensions
    captured_dims.clear()
    monkeypatch.setattr(
        qc_local,
        "_probe_export_streams",
        lambda path, **_kw: (
            {"streams": [], "format": {"duration": "2.0"}}
            if Path(path) == ref_v
            else {"streams": [probe_1080p["streams"][0]], "format": {"duration": "2.0"}}
        ),
    )
    rep_fallback = qc_local.inspect_export_media(
        dist_v,
        profile="facebook-1080p60",
        reference_video=ref_v,
        check_keyframes=False,
        check_loudness=False,
        check_flash=False,
        check_c2pa=False,
    )
    assert (captured_dims["width"], captured_dims["height"]) == (1920, 1080)
    assert rep_fallback["vmaf"]["models"] == ["vmaf_v0.6.1neg"]
    s2_cmds: list[list[str]] = []
    monkeypatch.setattr(
        qc_local,
        "_common_run_subprocess",
        lambda argv, **_kw: (
            s2_cmds.append(list(argv)) or types.SimpleNamespace(returncode=0, stdout="88.5\n", stderr="")
        ),
    )
    for bin_name, expect_subcmd in (
        ("/usr/local/bin/ssimulacra2_rs", True),
        ("C:/tools/SSIMULACRA2_RS.EXE", True),
        ("/usr/bin/ssimulacra2", False),
    ):
        monkeypatch.setattr(qc_local, "ssimulacra2_available", lambda _b=bin_name: _b)
        res_s2 = qc_local.measure_image_ssimulacra2(img_b, img_a)
        assert res_s2["ok"] is True and res_s2["score"] == 88.5
        assert s2_cmds[-1] == (
            [bin_name, "image", str(img_a), str(img_b)] if expect_subcmd else [bin_name, str(img_a), str(img_b)]
        )
    monkeypatch.setattr(
        qc_local,
        "_core_measure_loudness",
        lambda *_a, **_kw: {
            "parsed": True,
            "lufs": -14.0,
            "lra": 14.5,
            "true_peak": -1.5,
            "short_term_max_lufs": -7.8,
            "momentary_max_lufs": -5.2,
            "lra_applicable": False,
            "silence": [],
        },
    )
    for meas in (qc_local.measure_audio_loudness_and_silence(dist_v), qc_local._measure_export_loudness(dist_v)):
        assert (
            meas["short_term_max_lufs"] == -7.8
            and meas["momentary_max_lufs"] == -5.2
            and meas["lra_applicable"] is False
        )


def test_standards_readiness_gate_propagates_codec_c2pa_and_iso9241_failures(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    """check_standards_readiness propagates codec, C2PA, and ISO 9241 failures and distinguishes missing ffmpeg vs
    missing encoders.
    """
    from components import tokens as tok
    from pipeline import audio_master, captions

    ep = tmp_path / "videos" / "std_ep"
    (ep / "captions").mkdir(parents=True)
    captions.write_ttml(
        [{"start": 0.0, "end": 2.0, "lines": ["اختبار عربي 2026"]}],
        ep / "captions" / "captions.ar.ttml",
        language="ar",
        apply_rtl=True,
    )
    captions.write_ttml(
        [{"start": 0.0, "end": 2.0, "lines": ["English test 2026"]}],
        ep / "captions" / "captions.en.ttml",
        language="en",
        apply_rtl=False,
    )
    iso_ok = qc_local.check_iso_9241_ergonomics()
    assert (
        iso_ok["ok"] is True
        and iso_ok["standards"] == ("ISO 9241-11", "ISO 9241-210")
        and iso_ok["dimensions"] == {"effectiveness": True, "efficiency": True, "satisfaction": True}
    )
    monkeypatch.setattr(qc_local.shutil, "which", lambda *_a, **_kw: None)
    v_skip, a_skip = qc_local.detect_experimental_video_codecs(), qc_local.inspect_audio_codec_readiness()
    assert v_skip["ok"] is True and v_skip["status"] == "SKIPPED_MISSING_TOOL" and v_skip["ffmpeg_available"] is False
    assert a_skip["ok"] is True and a_skip["status"] == "SKIPPED_MISSING_TOOL" and a_skip["ffmpeg_available"] is False
    std_headless = qc_local.check_standards_readiness(
        episode_dir=ep, repo_root=tmp_path, require_runtime_encoders=False
    )
    assert (
        std_headless["ok"] is True
        and std_headless["warnings"]
        and "runtime encoders unverified" in std_headless["detail"]
    )
    std_strict = qc_local.check_standards_readiness(episode_dir=ep, repo_root=tmp_path, require_runtime_encoders=True)
    assert (
        std_strict["ok"] is False
        and any("libx265" in v for v in std_strict["violations"])
        and any("aac" in v.lower() for v in std_strict["violations"])
    )
    monkeypatch.setattr(qc_local.shutil, "which", lambda name: "/usr/bin/ffmpeg" if name == "ffmpeg" else None)
    monkeypatch.setattr(audio_master, "ffmpeg_supports_libx265", lambda **_kw: False)
    monkeypatch.setattr(
        audio_master,
        "detect_youtube_audio_codec_readiness",
        lambda **_kw: {
            "aac_lc_available": False,
            "opus_available": False,
            "eclipsa_iamf_muxer_available": False,
            "eclipsa_audio_standard": audio_master.ECLIPSA_AUDIO_STANDARD,
        },
    )
    std_broken_enc = qc_local.check_standards_readiness(
        episode_dir=ep, repo_root=tmp_path, require_runtime_encoders=False
    )
    assert (
        std_broken_enc["ok"] is False
        and std_broken_enc["video_codecs"]["ok"] is False
        and std_broken_enc["audio_codecs"]["ok"] is False
    )
    assert any("libx265" in v for v in std_broken_enc["violations"]) and any(
        "aac" in v.lower() for v in std_broken_enc["violations"]
    )
    monkeypatch.setattr(audio_master, "ffmpeg_supports_libx265", lambda **_kw: True)
    monkeypatch.setattr(
        audio_master,
        "detect_youtube_audio_codec_readiness",
        lambda **_kw: {
            "aac_lc_available": True,
            "opus_available": True,
            "eclipsa_iamf_muxer_available": False,
            "eclipsa_audio_standard": audio_master.ECLIPSA_AUDIO_STANDARD,
        },
    )
    std_verified = qc_local.check_standards_readiness(episode_dir=ep, repo_root=tmp_path)
    assert (
        std_verified["ok"] is True
        and not std_verified["warnings"]
        and "HEVC/AAC-LC encoders verified" in std_verified["detail"]
    )
    for attr, fake_fn, tok_str in (
        (
            "inspect_c2pa_provenance_readiness",
            lambda *_a, **_kw: {"ok": False, "tool_available": False, "detail": "C2PA failed"},
            "C2PA failed",
        ),
        (
            "check_iso_9241_ergonomics",
            lambda: {"ok": False, "violations": ["ISO 9241-11 violation"]},
            "ISO 9241-11 violation",
        ),
    ):
        with monkeypatch.context() as mp:
            mp.setattr(qc_delivery, attr, fake_fn)
            assert_audit_violations(qc_local.check_standards_readiness(episode_dir=ep, repo_root=tmp_path), tok_str)
    with monkeypatch.context() as mp:
        mp.setattr(tok, "MIN_FONT_SIZE", 12)
        mp.setattr(
            tok,
            "OPACITY",
            SimpleNamespace(
                min_card=0.5, max_card=0.99, glass=0.4, info=0.9, stat=0.9, kpi=0.9, plate=0.9, pill=0.9, scrim=0.9
            ),
        )
        bad_iso = qc_local.check_iso_9241_ergonomics()
        assert (
            bad_iso["ok"] is False
            and bad_iso["dimensions"]["effectiveness"] is False
            and bad_iso["dimensions"]["satisfaction"] is False
        )


def test_offline_url_hardening_ssimulacra2_and_asset_digest_caching(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, write_files
):
    """Offline URL hardening, SSIMULACRA2 path resolution, and visual asset digest caching/freshness."""
    from pipeline import build_video as bv

    for blocked in (
        "https://0x7f000001/a.png",
        "https://2130706433/a.png",
        "https://0177.0.0.1/a.png",
        "https://127.1/a.png",
        "https://localhost/a.png",
        "https://printer.local/a.png",
        "https://metadata.google.internal/computeMetadata",
        "https://intranet/logo.svg",
    ):
        assert media_selector.is_url_allowed(blocked) is False, f"Expected {blocked} to be rejected offline"
    assert not hasattr(qc_local, "_RAW_IMAGE_OPEN_EXEMPT_LINES")
    (tmp_path / "sub").mkdir()
    write_files({"ref.png": b"png", "dist.png": b"png"}, root=tmp_path)
    ref_p, dist_p = tmp_path / "sub" / ".." / "ref.png", tmp_path / "sub" / ".." / "dist.png"
    seen_cmd: list[str] = []
    monkeypatch.setattr(
        qc_local.shutil, "which", lambda name: "/usr/bin/ssimulacra2" if name == "ssimulacra2" else None
    )
    monkeypatch.setattr(
        qc_local.subprocess,
        "run",
        lambda cmd, **_kw: (
            seen_cmd.__setitem__(slice(None), list(cmd)) or SimpleNamespace(returncode=0, stdout="92.5\n", stderr="")
        ),
    )
    ssim_res = qc_local.measure_image_ssimulacra2(dist_p, ref_p)
    assert (
        ssim_res["ok"] is True
        and ssim_res["score"] == 92.5
        and seen_cmd == ["/usr/bin/ssimulacra2", str(ref_p.resolve()), str(dist_p.resolve())]
    )
    assert {"brand", "emblems", "people", "products", "fonts", "icons"}.issubset(bv._VISUAL_ASSET_SUBDIRS)
    ep = tmp_path / "videos" / "ep"
    write_files(
        {
            "videos/ep/chapters/shots01_demo.py": "class S01Demo:\n    pass\n",
            "videos/ep/clips/S01Demo.png": b"png",
            "assets/products/item.png": b"v1",
            "assets/fonts/cairo.ttf": b"f1",
            "assets/icons/badge.svg": b"<svg/>",
        },
        root=tmp_path,
    )
    prod_f, icon_f = tmp_path / "assets" / "products" / "item.png", tmp_path / "assets" / "icons" / "badge.svg"
    d1 = bv._shared_visual_assets_digest(tmp_path)
    assert d1 == bv._shared_visual_assets_digest(tmp_path)
    prod_f.write_bytes(b"v2-updated")
    os.utime(prod_f, (prod_f.stat().st_atime + 5, prod_f.stat().st_mtime + 5))
    assert bv._shared_visual_assets_digest(tmp_path) != d1
    old_ts = 1_700_000_000.0
    for rel in (
        "videos/ep/chapters/shots01_demo.py",
        "assets/products/item.png",
        "assets/fonts/cairo.ttf",
        "assets/icons/badge.svg",
        "videos/ep/clips/S01Demo.png",
    ):
        os.utime(tmp_path / rel, (old_ts, old_ts))
    os.utime(icon_f, (old_ts + 100.0, old_ts + 100.0))
    assert_audit_violations(qc_local.check_clip_freshness(episode_dir=ep, repo_root=tmp_path), "S01Demo")


def test_iraq_pass_ast_editorial_rules_and_8k_plate_scaling():
    """IraqPass phone emblem/icon/scan_arc AST rules, fit_width > 10.4 cap, and 8K foreground plate scaling."""
    from components import realmedia as rm_mod

    bad_src = (
        "class S01Bad(ShotScene):\n"
        "    def construct(self):\n"
        "        p1 = iraq_pass_phone(title_text='IraqPass', emblem_text='IP', show_scan_arc=True)\n"
        "        p2 = smartphone_mockup(title_text='عراق باس', icon_name='fingerprint')\n"
        "        x = fit_width(p1, 10.8)\n"
        "        y = fit_width(p2, max_w=11.0)\n"
    )
    from pipeline import episode as ep_mod

    ep_rules = ep_mod.load_episode_plugin("iraq-digital-govt", repo_root=REPO_ROOT).editorial_rules
    jv = "\n".join(_scan_chapter_ast(bad_src, rel="videos/demo/chapters/shots01_bad.py", editorial_rules=ep_rules))
    for tok in ("IraqPass", "fingerprint", "show_scan_arc", "؟", "10.4"):
        assert tok in jv
    w_1080, s_1080 = rm_mod._foreground_raster_scale(4.0, min_px=400, baseline_px=800, target_size=(1920, 1080))
    w_8k, s_8k = rm_mod._foreground_raster_scale(4.0, min_px=400, baseline_px=800, target_size=(7680, 4320))
    assert w_8k > w_1080 and s_8k > s_1080


def test_canonical_manifest_qc_series_camera_prefixes_themes_notes_and_relevance(tmp_path: Path, write_json):
    """Verify Wikimedia camera-prefix series normalization, empty remote source_url rejection, context_ar drift, and
    provenance notes.
    """
    tsub_urls = [
        f"https://upload.wikimedia.org/wikipedia/commons/a/a{i}/TSUBAME4.0_P5160{num}.jpg"
        for i, num in enumerate(("972", "975", "979", "995"))
    ]
    assert not hasattr(qc_local, "_normalize_wikimedia_series_stem") and not hasattr(
        qc_local, "_audit_manifest_series_reuse"
    )
    assert {media_selector.normalize_wikimedia_series_stem(u) for u in tsub_urls} == {"tsubame4.0"}
    for prefix in ("P", "DSC", "DSCF", "DSCN", "IMG", "PXL", "DJI", "SAM", "CIMG", "MVIMG"):
        assert (
            media_selector.normalize_wikimedia_series_stem(
                f"https://upload.wikimedia.org/wikipedia/commons/b/b1/Baghdad_Bridge_{prefix}04219.jpg"
            )
            == "baghdad_bridge"
        )
    url_viols: list[str] = []
    media_selector._check_manifest_entry_allowlist_and_8k(
        {"source_type": "remote", "source_category": "real_photo", "source_url": ""},
        "ch02/empty.jpg",
        {"upload.wikimedia.org"},
        url_viols,
    )
    assert any("empty source_url" in v for v in url_viols)
    write_json(
        tmp_path / "videos" / qc_local.DEFAULT_EPISODE_SLUG / "media_themes.json",
        {"p1": {"query": "Baghdad skyline", "context_ar": "سياق بغداد الرسمي"}},
    )
    theme_viols: list[str] = []
    media_selector.audit_manifest_coverage_and_themes(
        [{"path": "ch01/p1.jpg", "query": "Baghdad skyline", "context_ar": "سياق مختلف"}],
        root=tmp_path,
        episode=None,
        discover_referenced_assets_fn=lambda _ep: {},
        violations=theme_viols,
    )
    assert any("context_ar drift" in v for v in theme_viols)
    mpath = write_json(
        tmp_path / "assets" / "media_manifest.json",
        [
            make_manifest_entry(
                path="ch01/p1.jpg",
                query="Baghdad skyline",
                context_ar="سياق بغداد الرسمي",
                source_url="https://upload.wikimedia.org/wikipedia/commons/a/a1/Intel_Server_Room.jpg",
                attribution="Wikimedia Commons (Intel_Server_Room.jpg)",
                source_width=4096,
                source_height=2304,
                is_8k=False,
                visual_verified=True,
                screening_method="visual_inspection_test",
                screening_notes="Native 8K plate (8192x5464)",
                semantic_score=0.99,
            )
        ],
    )
    res = qc_local.check_media_manifest_native_resolution(manifest_path=mpath, repo_root=tmp_path)
    assert_audit_violations(res, "dimension mismatch", "native 8K", "semantic_domain_mismatch", "semantic_score drift")
    assert media_selector._audit_manifest_provenance_notes({"visual_verified": True, "screening_notes": ""})


def _git_commit_at(repo: Path, ts: int | str, msg: str = "initial", *, init: bool = False) -> None:
    env = {
        **os.environ,
        "GIT_AUTHOR_NAME": "QC",
        "GIT_AUTHOR_EMAIL": "qc@example.test",
        "GIT_COMMITTER_NAME": "QC",
        "GIT_COMMITTER_EMAIL": "qc@example.test",
        "GIT_AUTHOR_DATE": f"{ts} +0000",
        "GIT_COMMITTER_DATE": f"{ts} +0000",
    }
    if init:
        subprocess.run(["git", "init", "-q"], cwd=str(repo), check=True, timeout=15)
    subprocess.run(["git", "add", "."], cwd=str(repo), check=True, timeout=15)
    subprocess.run(["git", "commit", "-q", "-m", msg], cwd=str(repo), env=env, check=True, timeout=15)


def test_clip_freshness_git_narrowing_and_manifest_diffs(tmp_path: Path, write_files):
    """Per-shot freshness narrows shot_helpers.py direct/transitive callers, ignores non-visual manifest edits, and
    fails closed on bad JSON.
    """
    png_bytes = (
        b"\x89PNG\r\n\x1a\n"
        + struct.pack(">I", 13)
        + b"IHDR"
        + struct.pack(">IIBBBBB", 1280, 720, 8, 2, 0, 0, 0)
        + b"\x00\x00\x00\x00"
    )
    repo = write_files(
        {
            "videos/demo/clips/ch01_S01Direct.png": png_bytes,
            "videos/demo/clips/ch01_S02Transitive.png": png_bytes,
            "videos/demo/clips/ch01_S03Clean.png": png_bytes,
            "components/shot_helpers.py": "def changed_fn(): return 1\ndef untouched_fn(): return 2\n",
            "videos/demo/chapters/_helpers.py": (
                "from components.shot_helpers import changed_fn\ndef wrap_changed(): return changed_fn()\n"
            ),
            "videos/demo/chapters/shots01_demo.py": (
                "from components.shot_helpers import changed_fn, untouched_fn\n"
                "from chapters._helpers import wrap_changed\nclass S01Direct:\n"
                "    def construct(self): return changed_fn()\nclass S02Transitive:\n"
                "    def construct(self): return wrap_changed()\nclass S03Clean:\n"
                "    def construct(self): return untouched_fn()\n"
            ),
        },
        root=tmp_path / "repo_helpers",
    )
    ep = repo / "videos" / "demo"
    _git_commit_at(repo, 1700000000, "initial", init=True)
    assert qc_local.check_clip_freshness(episode_dir=ep, repo_root=repo, strict=True)["ok"] is True
    (repo / "components" / "shot_helpers.py").write_text(
        "def changed_fn(): return 99\ndef untouched_fn(): return 2\n", encoding="utf-8"
    )
    _git_commit_at(repo, 1700003600, "edit changed_fn")
    res = qc_local.check_clip_freshness(episode_dir=ep, repo_root=repo, strict=True)
    joined = "\n".join(res["violations"])
    assert (
        not res["ok"]
        and "ch01_S01Direct.png" in joined
        and "ch01_S02Transitive.png" in joined
        and "ch01_S03Clean.png" not in joined
    )
    base_entries = [
        {"path": "a.jpg", "shots": ["S01A"], "content_sha256": "a" * 64, "scrim_opacity": 0.6, "screening_notes": "v1"},
        {"path": "b.jpg", "shots": ["S02B"], "content_sha256": "b" * 64, "scrim_opacity": 0.6, "screening_notes": "v1"},
    ]
    mrepo = write_files(
        {
            "videos/demo/clips/ch01_S01A.png": png_bytes,
            "videos/demo/clips/ch01_S02B.png": png_bytes,
            "videos/demo/chapters/shots01_demo.py": "class S01A:\n    pass\nclass S02B:\n    pass\n",
            "assets/media_manifest.json": json.dumps(base_entries),
        },
        root=tmp_path / "repo_manifest",
    )
    mep, manifest = mrepo / "videos" / "demo", mrepo / "assets" / "media_manifest.json"
    _git_commit_at(mrepo, 1700000000, "initial", init=True)
    non_vis = [dict(base_entries[0], screening_notes="v2 note"), dict(base_entries[1])]
    manifest.write_text(json.dumps(non_vis), encoding="utf-8")
    _git_commit_at(mrepo, 1700003600, "non-vis")
    assert qc_local.check_clip_freshness(episode_dir=mep, repo_root=mrepo, strict=True)["ok"] is True
    manifest.write_text(json.dumps([dict(non_vis[0], content_sha256="c" * 64), dict(non_vis[1])]), encoding="utf-8")
    _git_commit_at(mrepo, 1700007200, "vis")
    res_vis = qc_local.check_clip_freshness(episode_dir=mep, repo_root=mrepo, strict=True)
    assert (
        not res_vis["ok"]
        and "ch01_S01A.png" in "\n".join(res_vis["violations"])
        and "ch01_S02B.png" not in "\n".join(res_vis["violations"])
    )
    manifest.write_text("{broken json", encoding="utf-8")
    _git_commit_at(mrepo, 1700010800, "broken")
    assert_audit_violations(
        qc_local.check_clip_freshness(episode_dir=mep, repo_root=mrepo, strict=True), "ch01_S01A.png", "ch01_S02B.png"
    )


def test_ast_bold_headings_and_fit_width_guards():
    """AST rules enforce BOLD on heading editorial_line (>=42pt), scaled_ar_label (>=34pt), and fit_width <= 10.4."""
    bad_src = (
        "class S99Heading(ShotScene):\n"
        "    def construct(self):\n"
        "        h1 = editorial_line('عنوان رئيسي', size=42, weight='NORMAL')\n"
        "        s1 = editorial_line('تسمية فرعية', size=28, weight=BOLD)\n"
        "        h2 = scaled_ar_label('عنوان بطاقة', size=34)\n"
        "        h3 = _ar_scaled('عنوان فرعي', 36, weight='Regular')\n"
        "        w1 = fit_width(h1, 11.2)\n"
        "        w2 = fit_width(h2, max_w=10.8)\n"
        "        w3 = fit_width(h3, width=10.6)\n"
        "        self.cine(h1, s1, h2, h3, w1, w2, w3)\n"
    )
    bad_hits = "\n".join(_scan_chapter_ast(ast.parse(bad_src), "shots99_heading.py", is_chapter=True))
    assert "editorial_line(size=42, weight='NORMAL') strips BOLD" in bad_hits
    assert "editorial_line(size=28, weight='BOLD') uses BOLD on secondary" in bad_hits
    assert "scaled_ar_label(size=34) omits explicit weight=BOLD" in bad_hits
    assert "_ar_scaled(size=36, weight='REGULAR') strips BOLD" in bad_hits
    assert "fit_width(..., 11.2) exceeds HEADLINE_MAX_WIDTH" in bad_hits
    assert "fit_width(..., 10.8) exceeds HEADLINE_MAX_WIDTH" in bad_hits
    assert "fit_width(..., 10.6) exceeds HEADLINE_MAX_WIDTH" in bad_hits
    ok_src = (
        "class S99HeadingOk(ShotScene):\n"
        "    def construct(self):\n"
        "        h1 = editorial_line('عنوان رئيسي', size=42)\n"
        "        h2 = editorial_line('عنوان ثاني', size=44, weight=BOLD)\n"
        "        s1 = editorial_line('تسمية فرعية', size=28, weight='Regular')\n"
        "        h3 = scaled_ar_label('عنوان بطاقة', size=34, weight=BOLD)\n"
        "        h4 = _ar_scaled('بطاقة صغيرة', 26)\n"
        "        w1 = fit_width(h1, 10.4)\n"
        "        w2 = fit_width(h2, width=10.2)\n"
        "        self.cine(h1, h2, s1, h3, h4, w1, w2)\n"
    )
    assert _scan_chapter_ast(ast.parse(ok_src), "shots99_ok.py", is_chapter=True) == []


def test_manifest_coherence_brand_foreign_ar_and_domestic_guards(tmp_path: Path):
    """Manifest QC enforces 1.00 native 8K ratio floor and blocks corporate brands, Iraqi-AR foreign labs, and
    domestic/sign/riverbank plates.
    """
    assert qc_local.MIN_MANIFEST_NATIVE_8K_RATIO == 1.00
    mpath = tmp_path / "m.json"
    # 1. Ratio floor 0.55 rejects 1/3 (33.3%) and 1/2 (50.0%) and accepts 2/3 (66.7%)
    ratio_entries = [
        make_manifest_entry(
            path="p1.jpg",
            source_width=7680,
            source_height=4320,
            is_8k=True,
            source_url="https://upload.wikimedia.org/wikipedia/commons/a/a1/Baghdad_P1.jpg",
        ),
        make_manifest_entry(
            path="p2.jpg",
            source_width=4096,
            source_height=2304,
            is_8k=False,
            source_url="https://upload.wikimedia.org/wikipedia/commons/a/a2/Baghdad_P2.jpg",
        ),
        make_manifest_entry(
            path="p3.jpg",
            source_width=4096,
            source_height=2304,
            is_8k=False,
            source_url="https://upload.wikimedia.org/wikipedia/commons/a/a3/Baghdad_P3.jpg",
        ),
    ]
    mpath.write_text(json.dumps(ratio_entries), encoding="utf-8")
    low_res = qc_local.check_media_manifest_native_resolution(
        manifest_path=mpath, repo_root=tmp_path, min_native_8k_ratio=qc_local.MIN_MANIFEST_NATIVE_8K_RATIO
    )
    assert low_res["ok"] is False and any("min_native_8k_ratio" in v for v in low_res["violations"])
    mpath.write_text(
        json.dumps(
            [
                ratio_entries[0],
                make_manifest_entry(
                    path="p2b.jpg",
                    source_width=7680,
                    source_height=4320,
                    is_8k=True,
                    source_url="https://upload.wikimedia.org/wikipedia/commons/a/a4/Baghdad_P2B.jpg",
                ),
                make_manifest_entry(
                    path="p3b.jpg",
                    source_width=7680,
                    source_height=4320,
                    is_8k=True,
                    source_url="https://upload.wikimedia.org/wikipedia/commons/a/a5/Baghdad_P3B.jpg",
                ),
            ]
        ),
        encoding="utf-8",
    )
    ok_res = qc_local.check_media_manifest_native_resolution(
        manifest_path=mpath, repo_root=tmp_path, min_native_8k_ratio=qc_local.MIN_MANIFEST_NATIVE_8K_RATIO
    )
    assert ok_res["ok"] is True
    # 2. Corporate brand, Iraqi Arabic ministry foreign US lab (no English MENA tokens), residential interior, traffic
    # sign, rural riverbank
    bad_entries = [
        make_manifest_entry(
            path="b1.jpg",
            query="corporate office architecture",
            source_url=(
                "https://upload.wikimedia.org/wikipedia/commons/a/a1/"
                "Kolb_home_office_interior_design_by_Zalaba.jpg"
            ),
        ),
        make_manifest_entry(
            path="b2.jpg",
            query="scientific laboratory delegation",
            context_ar="دمج وزارة العلوم والتكنولوجيا",
            source_url="https://upload.wikimedia.org/wikipedia/commons/a/a2/Ames_National_Laboratory%2C_Iowa.jpg",
        ),
        make_manifest_entry(
            path="b3.jpg",
            query="government office interior",
            source_url="https://upload.wikimedia.org/wikipedia/commons/a/a3/Modern_living_room_sofa.jpg",
        ),
        make_manifest_entry(
            path="b4.jpg",
            query="Baghdad urban skyline",
            source_url="https://upload.wikimedia.org/wikipedia/commons/a/a4/No_parking_traffic_sign.jpg",
        ),
        make_manifest_entry(
            path="b5.jpg",
            query="ministry budget expansion",
            source_url="https://upload.wikimedia.org/wikipedia/commons/a/a5/Shatt_al-Basra_fishing_boat.jpg",
        ),
    ]
    mpath.write_text(json.dumps(bad_entries, ensure_ascii=False), encoding="utf-8")
    bad_res = qc_local.check_media_manifest_native_resolution(manifest_path=mpath, repo_root=tmp_path)
    joined = "\n".join(bad_res["violations"])
    assert bad_res["ok"] is False
    for expected in (
        "corporate brand token ('zalaba')",
        "foreign city/landmark mismatch ('iowa')",
        "residential interior",
        "traffic sign",
        "rural riverbank",
    ):
        assert expected in joined, f"Missing {expected!r} in:\n{joined}"


def test_qc_local_offline_phone_svg_and_camera_hud_guards(tmp_path: Path, write_files):
    ep_dir = tmp_path / "videos" / "demo"
    write_files(
        {
            "chapters/shots02_bad.py": (
                "class S13Bad:\n    def construct(self):\n"
                "        p = smartphone_mockup(icon_name='wifi-off', show_status_chrome=True, offline=False)\n"
                "        svg_badge = SVGMobject('assets/icons/iraqpass_health_2021.svg')\n"
                "        mark_lint_ignore(svg_badge)\n"
            )
        },
        root=ep_dir,
    )
    assert_audit_violations(
        qc_local.audit_static_scene_and_rtl_ast(episode_dir=ep_dir, repo_root=tmp_path),
        "offline=False",
        "iraqpass_health_2021.svg",
        "loaded SVG assets",
    )
    assert qc_local.check_camera_and_hud_contracts(repo_root=REPO_ROOT)["ok"] is True


def test_check_retention_pacing_rejects_injected_defects(tmp_path: Path):
    ep_dir = tmp_path / "videos" / "demo"
    (ep_dir / "chapters").mkdir(parents=True)
    (ep_dir / "script_segments.json").write_text(
        json.dumps(
            {
                "timeline_duration_s": 500.0,
                "segments": [
                    {
                        "kind": "narration",
                        "chapter": 1,
                        "start_s": 0.0,
                        "end_s": 250.0,
                        "ar": "كلمة أولى وبداية قصة عراقية",
                    },
                    {
                        "kind": "narration",
                        "chapter": 4,
                        "start_s": 250.0,
                        "end_s": 500.0,
                        "ar": "بس هنا تبدأ تفاصيل الأرقام",
                    },
                ],
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    (ep_dir / "chapters" / "drivers.py").write_text(
        "CH01_WORD_CUES = [\n"
        "    ('s01.a', 'كلمة أولى', 1.0),\n"
        "    ('s01.b', 'قصة عراقية', 15.0),\n"
        "]\n"
        "CH04_WORD_CUES = [\n"
        "    ('rehook.ch04_math_twist', 'بس', 20.0),\n"
        "]\n"
        "class Chapter01:\n"
        "    CAMERA_FOCUS_PUSHES = {'S01A': {'zoom': 1.06}}\n"
        "class Chapter04:\n"
        "    RETENTION_BEATS = [('rehook.ch04_math_twist', 'math', 'rehook_5m30_6m00')]\n",
        encoding="utf-8",
    )
    _checked, viols = qc_delivery._audit_aligned_retention_and_pacing(tmp_path, ep_dir)
    joined = "\n".join(viols)
    assert "inter-cue gap" in joined
    assert "single-word" in joined or "stopword" in joined
    assert "outside" in joined and "330" in joined
    assert "retention" in joined.lower() or "focus-push desert" in joined


def test_audit_main_title_scale_band_positive_and_negative(tmp_path: Path, write_files):
    """Verify audit_main_title_scale_band passes all 138 live shots at locked 52pt and rejects drift."""
    live = qc_local.audit_main_title_scale_band(repo_root=REPO_ROOT)
    assert (
        live["ok"] is True
        and live["checked_shots"] == 138
        and live["measured_titles"] == 138
        and live["min_pt"] == 52.0
        and live["max_pt"] == 52.0
    ), live["violations"][:5]
    write_files(
        {
            "good/videos/demo/chapters/shots01_good.py": (
                "class S01Good:\n"
                "    def build(self): main_title = scaled_ar_label('عنوان متوازن', size=52, max_width=6.6)\n"
                "class S02Good:\n    def build(self): hdr = grid.header_zone('عنوان قياسي', title_size=52)\n"
                "class S03GoodDefault:\n    def build(self): hdr = grid.header_zone('عنوان افتراضي')\n"
                "class S04GoodPortrait:\n"
                "    def build(self): title_mob = ar_title('عنوان بجانب صورة', size=52, max_width=6.6)\n"
            ),
            "bad/videos/demo/chapters/shots01_bad.py": (
                "class S01HugeHeader:\n    def build(self): hdr = grid.header_zone('عنوان ضخم', title_size=64)\n"
                "class S02HugePortrait:\n"
                "    def build(self): title_mob = fit_arabic_text('عنوان كبير', size=SIZE.headline, max_width=6.6)\n"
                "class S03TinyPortrait:\n"
                "    def build(self): title_mob = scaled_ar_label('عنوان صغير', size=38, max_width=5.4)\n"
                "class S04CrampedHeader:\n    def build(self): hdr = grid.header_zone('عنوان مضغوط', title_size=48)\n"
                "class S05MissingTitle:\n    def build(self): pass\n"
            ),
        }
    )
    good_res = qc_local.audit_main_title_scale_band(
        episode_dir=tmp_path / "good" / "videos" / "demo", repo_root=tmp_path / "good"
    )
    assert good_res["ok"] is True and good_res["checked_shots"] == 4 and good_res["measured_titles"] == 4, good_res[
        "violations"
    ]
    bad_res = qc_local.audit_main_title_scale_band(
        episode_dir=tmp_path / "bad" / "videos" / "demo", repo_root=tmp_path / "bad"
    )
    assert len(bad_res["violations"]) == 5
    assert_audit_violations(
        bad_res,
        "S01HugeHeader",
        "oversized",
        "S02HugePortrait",
        "64pt",
        "S03TinyPortrait",
        "too small/cramped",
        "S04CrampedHeader",
        "48pt",
        "S05MissingTitle",
        "no main shot title size detected",
    )


@pytest.mark.requires_pil
def test_logo_palette_pil_fallback_when_numpy_unavailable(monkeypatch: pytest.MonkeyPatch, tmp_path: Path):
    """Verify _load_reference_logo_palette and _evaluate_top_left_logo_palette work without numpy."""
    from PIL import Image as pil_image

    Image = pil_image
    ref_logo = REPO_ROOT / "assets" / "brand" / "logo_nobg.png"
    qc_local._LOGO_PALETTE_REF_CACHE.clear()
    ref_with_np = qc_local._load_reference_logo_palette(ref_logo)
    assert ref_with_np is not None and ref_with_np["blue_ratio"] >= 0.0
    # Build a synthetic 320x180 PNG with gold/blue pixels in the top-left logo box
    img = Image.new("RGBA", (320, 180), (14, 17, 26, 255))
    for y in range(6, 28):
        for x in range(6, 28):
            img.putpixel((x, y), (226, 178, 72, 255))  # gold
        for x in range(28, 42):
            img.putpixel((x, y), (56, 130, 224, 255))  # blue
    with_np_eval = qc_local._evaluate_top_left_logo_palette(img, logo_reference_path=ref_logo)
    assert with_np_eval is not None
    # Now block numpy import and clear cache so the pure-PIL path executes
    monkeypatch.setitem(sys.modules, "numpy", None)
    qc_local._LOGO_PALETTE_REF_CACHE.clear()
    try:
        ref_pil = qc_local._load_reference_logo_palette(ref_logo)
        assert ref_pil is not None
        assert abs(ref_pil["gold_ratio"] - ref_with_np["gold_ratio"]) < 0.02
        assert abs(ref_pil["blue_ratio"] - ref_with_np["blue_ratio"]) < 0.02
        pil_eval = qc_local._evaluate_top_left_logo_palette(img, logo_reference_path=ref_logo)
        assert pil_eval is not None
        assert pil_eval["ok"] == with_np_eval["ok"]
        assert pil_eval.get("reasons") == with_np_eval.get("reasons")
    finally:
        qc_local._LOGO_PALETTE_REF_CACHE.clear()


def test_typography_ast_guards_reject_body_ar_title_and_header_drift(tmp_path: Path):
    """Verify AST guards reject ar_title for body copy and header_zone title_size != 52."""
    ep_dir = tmp_path / "videos" / "demo"
    ch_dir = ep_dir / "chapters"
    ch_dir.mkdir(parents=True)
    (ch_dir / "shots01_typo.py").write_text(
        "from components import ShotScene\n"
        "class S01BadTypo(ShotScene):\n"
        "    def construct(self):\n"
        "        hdr = g.header_zone('عنوان', title_size=48)\n"
        "        sub = ar_title('نص ثانوي', size=SIZE.body, weight='NORMAL')\n",
        encoding="utf-8",
    )
    res = qc_local.audit_static_scene_and_rtl_ast(ep_dir)
    joined = "\n".join(res["violations"])
    assert res["ok"] is False
    assert "header_zone(title_size=48)" in joined
    assert "ar_body_line()" in joined


def test_camera_hud_weighted_gate_unweighted_fail_closed_and_delivery_audit(tmp_path: Path, write_files):
    """Weighted camera_and_hud_contracts, fail-closed unweighted guard, and live delivery enforcement."""
    assert (
        qc_local.QUALITY_WEIGHTS.get("camera_and_hud_contracts") == 5
        and qc_local.QUALITY_WEIGHTS.get("root_pytest") == 25
        and sum(qc_local.QUALITY_WEIGHTS.values()) == 100
    )
    all_pass = [{"name": k, "ok": True, "detail": "ok"} for k in qc_local.QUALITY_WEIGHTS]
    cam_fail = [
        {
            "name": k,
            "ok": (k != "camera_and_hud_contracts"),
            "detail": "violation" if k == "camera_and_hud_contracts" else "ok",
        }
        for k in qc_local.QUALITY_WEIGHTS
    ]
    rep_cam_fail = qc_local.compute_quality_score(cam_fail)
    assert (
        rep_cam_fail["passed"] is False
        and rep_cam_fail["score"] == 95
        and "camera_and_hud_contracts" in qc_local.format_quality_score_report(rep_cam_fail)
    )
    rep_unweighted = qc_local.compute_quality_score(
        [*all_pass, {"name": "extra_unweighted_guard", "ok": False, "detail": "broken"}]
    )
    assert (
        rep_unweighted["score"] == 100
        and rep_unweighted["passed"] is False
        and len(rep_unweighted["unweighted_failures"]) == 1
    )
    assert rep_unweighted["unweighted_failures"][0][
        "name"
    ] == "extra_unweighted_guard" and "extra_unweighted_guard" in qc_local.format_quality_score_report(rep_unweighted)
    ep_dir = tmp_path / "videos" / "demo"
    ep_dir.mkdir(parents=True)
    ok_stub = {"ok": True, "violations": []}
    audit = qc_local.check_live_delivery_readiness(
        root_dir=tmp_path,
        episode_dir=ep_dir,
        cache=qc_local.DeliveryReadinessCache(
            camera_hud_contracts={
                "name": "camera_and_hud_contracts",
                "ok": False,
                "violations": ["synthetic 3D HUD violation"],
                "detail": "1 violation",
            },
            static_ast=ok_stub,
            portraits_audit=ok_stub,
            episode_facts_audit=ok_stub,
            clips_audit=ok_stub,
            freshness_audit=ok_stub,
        ),
    )
    assert "camera_and_hud_contracts" in audit["checks"] and audit["checks"]["camera_and_hud_contracts"]["ok"] is False
    assert_audit_violations(audit, "synthetic 3D HUD violation")
    write_files(
        {
            "wcag_override_repo/videos/demo/chapters/shots01_bad.py": (
                "class S01:\n    def build(self): return radial_gauge_3d(0.5, track_color='#3A2468')\n"
            )
        }
    )
    assert_audit_violations(
        qc_delivery._audit_ui_track_boundaries_and_overrides(repo_root=tmp_path / "wcag_override_repo"), "#3A2468"
    )


def _setup_freshness_git_repo(tmp_path: Path):
    """Initialize a minimal git repo fixture for clip freshness narrowing tests."""
    repo = tmp_path / "fresh_git_repo"
    ep = repo / "videos" / "demo"
    for d in (
        ep / "chapters",
        ep / "clips",
        repo / "components",
        repo / "assets" / "people",
        repo / "assets" / "fonts",
    ):
        d.mkdir(parents=True)
    (repo / "components" / "cards.py").write_text(
        "CONST_A = 1\n\ndef editorial_line():\n    return 1\n\ndef editorial_list():\n    return editorial_line()\n\n"
        "def unused_card():\n    return 2\n",
        encoding="utf-8",
    )
    (repo / "components" / "shot_helpers.py").write_text(
        "from components.cards import editorial_line\n\ndef layout_card_shot():\n    return editorial_line()\n",
        encoding="utf-8",
    )
    (ep / "chapters" / "_helpers.py").write_text(
        "from components.cards import editorial_list\n\ndef ch_wrap():\n    return editorial_list()\n",
        encoding="utf-8",
    )
    (ep / "chapters" / "shots01_direct.py").write_text(
        "from components.cards import editorial_line\nfrom _helpers import ch_wrap\n"
        "class S01Direct:\n    def build(self):\n        return editorial_line()\n"
        "class S02Transitive:\n    def build(self):\n        return ch_wrap()\n"
        "class S03Untouched:\n    def build(self):\n        return 0\n",
        encoding="utf-8",
    )
    (ep / "chapters" / "shots02_nocards.py").write_text(
        "class S04NoCards:\n    def build(self):\n        return 0\n", encoding="utf-8"
    )
    (repo / "assets" / "people" / "portraits_metadata.json").write_text('{"v": 1}\n', encoding="utf-8")
    (repo / "assets" / "people" / "person.png").write_bytes(b"PNG0")
    (repo / "assets" / "fonts" / "Kufam-OFL.txt").write_text("OFL v1\n", encoding="utf-8")
    (repo / "assets" / "fonts" / "Kufam.ttf").write_bytes(b"TTF0")
    for cname in ("ch01_S01Direct.png", "ch01_S02Transitive.png", "ch01_S03Untouched.png", "ch02_S04NoCards.png"):
        (ep / "clips" / cname).write_bytes(b"PNG")

    def _git(*args: str, ts: str = "1700000000 +0000") -> None:
        env = {
            "GIT_AUTHOR_DATE": ts,
            "GIT_COMMITTER_DATE": ts,
            "GIT_AUTHOR_NAME": "t",
            "GIT_AUTHOR_EMAIL": "t@t",
            "GIT_COMMITTER_NAME": "t",
            "GIT_COMMITTER_EMAIL": "t@t",
        }
        subprocess.run(["git", *args], cwd=str(repo), check=True, capture_output=True, env=env)

    _git_commit_at(repo, 1700000000, "initial", init=True)
    return repo, ep, _git


def test_freshness_visual_asset_filtering_and_component_ast_narrowing(tmp_path: Path):
    """Non-visual asset metadata is excluded from freshness deps and strict components/*.py narrow per shot."""
    repo, ep, _git = _setup_freshness_git_repo(tmp_path)
    # 1. Editing non-visual metadata & license files triggers 0 stale clips
    (repo / "assets" / "people" / "portraits_metadata.json").write_text('{"v": 2}\n', encoding="utf-8")
    (repo / "assets" / "fonts" / "Kufam-OFL.txt").write_text("OFL v2\n", encoding="utf-8")
    _git("add", "assets/people/portraits_metadata.json", "assets/fonts/Kufam-OFL.txt")
    _git("commit", "-m", "meta", ts="1700001000 +0000")
    res_meta = qc_local.check_clip_freshness(episode_dir=ep, repo_root=repo, strict=True, mtime_slack_s=60.0)
    assert res_meta["ok"] is True and res_meta["stale_shots"] == []
    # 2. Editing only editorial_line in components/cards.py flags only direct + transitive callers
    (repo / "components" / "cards.py").write_text(
        "CONST_A = 1\n\ndef editorial_line():\n    return 99\n\ndef editorial_list():\n    return editorial_line()\n\n"
        "def unused_card():\n    return 2\n",
        encoding="utf-8",
    )
    _git("add", "components/cards.py")
    _git("commit", "-m", "edit editorial_line", ts="1700002000 +0000")
    res_narrow = qc_local.check_clip_freshness(episode_dir=ep, repo_root=repo, strict=True, mtime_slack_s=60.0)
    assert res_narrow["ok"] is False
    assert sorted(res_narrow["stale_shots"]) == ["ch01_S01Direct.png", "ch01_S02Transitive.png"]
    # 3. Editing an unused simple top-level constant stays narrowed; complex top-level stmt fails closed
    (repo / "components" / "cards.py").write_text(
        "CONST_A = 2\n\ndef editorial_line():\n    return 99\n\ndef editorial_list():\n    return editorial_line()\n\n"
        "def unused_card():\n    return 2\n",
        encoding="utf-8",
    )
    _git("add", "components/cards.py")
    _git("commit", "-m", "edit unused const", ts="1700003000 +0000")
    res_const = qc_local.check_clip_freshness(episode_dir=ep, repo_root=repo, strict=True, mtime_slack_s=60.0)
    assert res_const["ok"] is False and sorted(res_const["stale_shots"]) == [
        "ch01_S01Direct.png",
        "ch01_S02Transitive.png",
    ]
    (repo / "components" / "cards.py").write_text(
        "CONST_A, CONST_B = editorial_line(), 3\n\ndef editorial_line():\n    return 99\n\ndef editorial_list():\n"
        "    return editorial_line()\n\ndef unused_card():\n    return 2\n",
        encoding="utf-8",
    )
    _git("add", "components/cards.py")
    _git("commit", "-m", "edit complex assign", ts="1700004000 +0000")
    res_complex = qc_local.check_clip_freshness(episode_dir=ep, repo_root=repo, strict=True, mtime_slack_s=60.0)
    assert res_complex["ok"] is False and len(res_complex["stale_shots"]) == 4


def test_episode_plugin_warm_cache_zero_resolve_and_traversal_rejection(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    """load_episode_plugin warm string-slug cache hit performs 0 Path.resolve calls while rejecting traversal."""
    from pipeline import episode as ep_mod

    ep_root = tmp_path / "ep_cache_repo"
    ep_dir = ep_root / "videos" / "fast-slug"
    ep_dir.mkdir(parents=True)
    (ep_dir / "episode.json").write_text(
        json.dumps({"slug": "fast-slug", "title_ar": "حلقة اختبار سريعة"}), encoding="utf-8"
    )
    resolved_ep_root = ep_root.resolve()
    try:
        loaded = ep_mod.load_episode_plugin("fast-slug", repo_root=resolved_ep_root)
        assert loaded is not None and loaded.slug == "fast-slug"
        resolve_calls = 0
        orig_resolve = Path.resolve

        def _counting_resolve(self, *a, **kw):
            nonlocal resolve_calls
            resolve_calls += 1
            return orig_resolve(self, *a, **kw)

        monkeypatch.setattr(Path, "resolve", _counting_resolve)
        assert ep_mod.load_episode_plugin("fast-slug", repo_root=resolved_ep_root) is loaded
        assert ep_mod.load_episode_plugin("fast-slug", repo_root=str(resolved_ep_root)) is loaded
        assert resolve_calls == 0
        with pytest.raises(ValueError):
            ep_mod.load_episode_plugin("../outside", repo_root=resolved_ep_root)
        with pytest.raises(ValueError):
            ep_mod.load_episode_plugin("fast-slug/../../outside", repo_root=resolved_ep_root)
        assert resolve_calls > 0
        monkeypatch.setattr(Path, "resolve", orig_resolve)
    finally:
        ep_mod._EPISODE_PLUGIN_CACHE.pop((str(resolved_ep_root), "fast-slug"), None)


@pytest.mark.requires_pil
@pytest.mark.requires_numpy
def test_audit_clips_loads_reference_logo_palette_once(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    """audit_clips_directory loads _load_reference_logo_palette at most once across multiple PNGs."""
    from PIL import Image as pil_image, ImageDraw as pil_draw

    pal_repo = tmp_path / "pal_repo"
    pal_ep = pal_repo / "videos" / "pal-ep"
    (pal_ep / "clips").mkdir(parents=True)
    (pal_ep / "chapters").mkdir(parents=True)
    (pal_repo / "assets" / "brand").mkdir(parents=True)
    (pal_ep / "chapters" / "shots01_demo.py").write_text(
        "class S01A:\n    pass\nclass S02B:\n    pass\nclass S03C:\n    pass\n", encoding="utf-8"
    )
    ref_logo = pil_image.new("RGBA", (64, 64), (0, 0, 0, 0))
    ref_draw = pil_draw.Draw(ref_logo)
    ref_draw.rectangle((4, 4, 44, 44), fill=(55, 70, 220, 255))
    ref_draw.rectangle((44, 4, 60, 44), fill=(220, 170, 40, 255))
    ref_logo.save(pal_repo / "assets" / "brand" / "logo_nobg.png")
    for cname in ("ch01_S01A.png", "ch01_S02B.png", "ch01_S03C.png"):
        im = pil_image.new("RGB", (128, 72), (18, 0, 43))
        d = pil_draw.Draw(im)
        d.rectangle((2, 2, 10, 10), fill=(55, 70, 220))
        d.rectangle((10, 2, 14, 10), fill=(220, 170, 40))
        d.rectangle((32, 20, 96, 52), fill=(240, 240, 245))
        im.save(pal_ep / "clips" / cname)
    palette_load_calls = 0
    orig_load_palette = qc_local._load_reference_logo_palette

    def _counting_load_palette(path):
        nonlocal palette_load_calls
        palette_load_calls += 1
        return orig_load_palette(path)

    monkeypatch.setattr(qc_visual, "_load_reference_logo_palette", _counting_load_palette)
    clips_res = qc_local.audit_clips_directory(
        episode_dir=pal_ep,
        repo_root=pal_repo,
        expected_size=(128, 72),
        check_flat_background=False,
        include_visual_qc=True,
        check_cicp=False,
        check_logo_palette=True,
        max_workers=1,
    )
    assert palette_load_calls == 1
    assert len((clips_res.get("visual_qc") or {}).get("logo_palettes") or {}) == 3


@pytest.mark.requires_pil
@pytest.mark.requires_numpy
def test_visual_qc_sat_mask_ratio_numpy_and_pil_parity(np_mod):
    """Summed-area table _mask_ratio matches direct NumPy reference and pure-PIL foreground mask."""
    from PIL import Image as pil_image, ImageDraw as pil_draw

    test_im = pil_image.new("RGB", (128, 72), (18, 0, 43))
    td = pil_draw.Draw(test_im)
    td.rectangle((20, 12, 108, 60), fill=(235, 235, 240))
    td.rectangle((0, 68, 40, 72), fill=(250, 200, 80))
    td.rectangle((112, 0, 128, 30), fill=(240, 60, 200))
    boxes = [
        (18, 0, 128, 7),
        (0, 65, 128, 72),
        (0, 13, 12, 72),
        (116, 0, 128, 72),
        (0, 70, 128, 72),
        (12, 64, 116, 72),
        (12, 7, 116, 65),
        (14, 0, 17, 13),
        (0, 13, 14, 16),
    ]
    np = np_mod
    np_mask_ratio, *_ = qc_local._compute_visual_qc_metrics_numpy(
        np,
        test_im,
        arr=None,
        w=128,
        h=72,
        mx=12,
        my=7,
        cw=17,
        ch=14,
        bright_luma_threshold=qc_local.VISUAL_QC_LUMA_THRESHOLD,
        color_peak_threshold=qc_local.VISUAL_QC_COLOR_PEAK_THRESHOLD,
        edge_threshold=qc_local.VISUAL_QC_EDGE_THRESHOLD,
    )
    rgb_arr = np.asarray(test_im, dtype=np.uint8)
    gray = (
        rgb_arr[:, :, 0].astype(np.float32) * 0.299
        + rgb_arr[:, :, 1].astype(np.float32) * 0.587
        + rgb_arr[:, :, 2].astype(np.float32) * 0.114
    )
    edge = np.zeros_like(gray)
    edge[1:-1, 1:-1] = (
        8.0 * gray[1:-1, 1:-1]
        - gray[:-2, :-2]
        - gray[:-2, 1:-1]
        - gray[:-2, 2:]
        - gray[1:-1, :-2]
        - gray[1:-1, 2:]
        - gray[2:, :-2]
        - gray[2:, 1:-1]
        - gray[2:, 2:]
    )
    fg_ref = (gray >= float(qc_local.VISUAL_QC_LUMA_THRESHOLD)) | (
        (
            np.maximum(np.maximum(rgb_arr[:, :, 0], rgb_arr[:, :, 1]), rgb_arr[:, :, 2])
            >= int(qc_local.VISUAL_QC_COLOR_PEAK_THRESHOLD)
        )
        & (np.clip(edge, 0.0, 255.0) >= float(qc_local.VISUAL_QC_EDGE_THRESHOLD))
    )
    for x0, y0, x1, y1 in boxes:
        expected_np = round(float(np.count_nonzero(fg_ref[y0:y1, x0:x1])) / float((y1 - y0) * (x1 - x0)), 4)
        assert np_mask_ratio((x0, y0, x1, y1)) == expected_np
    pil_fg_ref = qc_local._build_visual_qc_foreground_mask(
        test_im,
        luma_threshold=qc_local.VISUAL_QC_LUMA_THRESHOLD,
        color_peak_threshold=qc_local.VISUAL_QC_COLOR_PEAK_THRESHOLD,
        edge_threshold=qc_local.VISUAL_QC_EDGE_THRESHOLD,
    )
    assert pil_fg_ref.size == (128, 72)


def test_check_clip_freshness_batched_git_cat_file_and_zero_git_show(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, write_files
):
    """check_clip_freshness uses <= 3 git subprocesses (git log, git status, git cat-file --batch) and 0 git show calls.
    """
    git_repo = tmp_path / "batched_fresh_repo"
    git_ep = git_repo / "videos" / "demo-ep"
    write_files(
        {
            "assets/people/أحمد كاظم.png": b"PNG0",
            "components/cards.py": "def fn_a():\n    return 1\n\ndef fn_b():\n    return 2\n",
            "videos/demo-ep/chapters/shots01_intro.py": (
                "from components.cards import fn_a, fn_b\nclass S01Changed:\n    def build(self): return fn_a()\n"
                "class S02Manifest:\n    def build(self): return fn_b()\nclass S03Clean:\n"
                "    def build(self): return fn_b()\n"
            ),
            "videos/demo-ep/chapters/shots02_other.py": "class S04Other:\n    def build(self): return 0\n",
            "assets/media_manifest.json": json.dumps(
                [{"shots": ["S02Manifest"], "path": "a.jpg", "content_sha256": "111"}]
            ),
            **{
                f"videos/demo-ep/clips/{c}": b"PNG"
                for c in ("ch01_S01Changed.png", "ch01_S02Manifest.png", "ch01_S03Clean.png", "ch02_S04Other.png")
            },
        },
        root=git_repo,
    )
    _git_commit_at(git_repo, 1700000000, "init", init=True)
    write_files(
        {
            "components/cards.py": "def fn_a():\n    return 99\n\ndef fn_b():\n    return 2\n",
            "videos/demo-ep/chapters/shots01_intro.py": (
                "from components.cards import fn_a, fn_b\nclass S01Changed:\n    def build(self): return fn_a() + 1\n"
                "class S02Manifest:\n    def build(self): return fn_b()\nclass S03Clean:\n"
                "    def build(self): return fn_b()\n"
            ),
            "assets/media_manifest.json": json.dumps(
                [{"shots": ["S02Manifest"], "path": "a.jpg", "content_sha256": "222"}]
            ),
        },
        root=git_repo,
    )
    _git_commit_at(git_repo, 1700002000, "update deps")
    git_cmds: list[list[str]] = []
    orig_run_sub = qc_visual._common_run_subprocess
    monkeypatch.setattr(
        qc_visual,
        "_common_run_subprocess",
        lambda cmd, *a, **kw: (
            (git_cmds.append([str(x) for x in cmd]) if cmd and str(cmd[0]) == "git" else None)
            or orig_run_sub(cmd, *a, **kw)
        ),
    )
    fresh_res = qc_local.check_clip_freshness(episode_dir=git_ep, repo_root=git_repo, strict=True, mtime_slack_s=60.0)
    assert fresh_res["ok"] is False and sorted(fresh_res["stale_shots"]) == [
        "ch01_S01Changed.png",
        "ch01_S02Manifest.png",
    ]
    assert len(git_cmds) <= 3 and not any(len(c) >= 2 and c[1] == "show" for c in git_cmds)
    assert sum(1 for c in git_cmds if len(c) >= 3 and c[1] == "cat-file" and c[2] == "--batch") == 1


def test_qc_local_main_forwards_precomputed_audits_to_live_delivery(monkeypatch: pytest.MonkeyPatch):
    """qc_local.main() forwards precomputed static_ast, portraits, and episode_facts into check_live_delivery_readiness.
    """
    s_ast, s_port, s_facts = (
        {"ok": True, "violations": [], "s": "ast"},
        {"ok": True, "violations": [], "s": "port"},
        {"ok": True, "violations": [], "s": "facts"},
    )
    captured: dict[str, object] = {}
    monkeypatch.setattr(
        qc_local,
        "evaluate_quality_gate",
        lambda **_kw: {
            "score": 100,
            "passed": True,
            "checks": [],
            "standards_readiness": {"ok": True},
            "editorial_bidi_hygiene": {"ok": True},
            "_clips_audit": {"ok": True, "violations": []},
            "_freshness_audit": {"ok": True, "violations": []},
            "_camera_hud_contracts": {"ok": True, "violations": []},
            "_static_ast": s_ast,
            "_portraits_audit": s_port,
            "_episode_facts_audit": s_facts,
        },
    )
    monkeypatch.setattr(qc_local, "format_quality_score_report", lambda _r: "")
    monkeypatch.setattr(qc_local, "format_live_delivery_report", lambda _r: "")
    monkeypatch.setattr(
        qc_local, "check_live_delivery_readiness", lambda **kw: captured.update(kw) or {"ok": True, "violations": []}
    )
    qc_local.main([])
    assert (
        captured["cache"].static_ast is s_ast
        and captured["cache"].portraits_audit is s_port
        and captured["cache"].episode_facts_audit is s_facts
    )


def test_pipeline_import_dag_and_zero_dual_import_shims(repo_ast_cache):
    """Verify strict Layer-0 DAG in pipeline/common.py and zero dual-import shims across actionable pipeline/ modules.
    """
    common_tree = repo_ast_cache.get_tree(REPO_ROOT / "pipeline" / "common.py")
    common_comp_imports = [
        node.lineno
        for node in ast.walk(common_tree)
        if (
            (isinstance(node, ast.ImportFrom) and (node.module or "").startswith("components"))
            or (isinstance(node, ast.Import) and any(a.name.startswith("components") for a in node.names))
        )
    ]
    assert not common_comp_imports, f"pipeline/common.py must not import components.*: lines {common_comp_imports}"
    excluded_pipeline_files = {"thumbnail_gen.py", "brand_assets.py"}
    sibling_names = {p.stem for p in (REPO_ROOT / "pipeline").glob("*.py")}
    shim_hits: list[str] = []
    for path in sorted((REPO_ROOT / "pipeline").glob("*.py")):
        if path.name in excluded_pipeline_files:
            continue
        tree = repo_ast_cache.get_tree(path)
        for node in ast.walk(tree):
            if not isinstance(node, ast.Try):
                continue
            catches_import_error = any(
                (isinstance(h.type, ast.Name) and h.type.id == "ImportError")
                or (
                    isinstance(h.type, ast.Tuple)
                    and any(isinstance(e, ast.Name) and e.id == "ImportError" for e in h.type.elts)
                )
                for h in node.handlers
            )
            if not catches_import_error:
                continue
            for inner in ast.walk(node):
                if isinstance(inner, ast.ImportFrom):
                    mod = inner.module or ""
                    if mod.startswith(("pipeline.", "components.", "plan.")) or mod in sibling_names:
                        shim_hits.append(f"{path.name}:{node.lineno}")
                        break
                elif isinstance(inner, ast.Import):
                    if any(
                        a.name.startswith(("pipeline.", "components.", "plan.")) or a.name in sibling_names
                        for a in inner.names
                    ):
                        shim_hits.append(f"{path.name}:{node.lineno}")
                        break
    assert not shim_hits, f"Dual-import try/except ImportError shims remain: {shim_hits}"


def test_pipeline_config_driven_rules_and_headless_import_safety(repo_ast_cache):
    """Verify config-driven rules, declarative media provider specs, and headless pipeline import safety without Manim.
    """
    from pipeline import audio_master, common, media_selector

    qc_tree = repo_ast_cache.get_tree(REPO_ROOT / "pipeline" / "qc_local.py")
    plan_imports = [
        node.lineno
        for node in ast.walk(qc_tree)
        if (
            (isinstance(node, ast.ImportFrom) and (node.module or "").startswith("plan"))
            or (isinstance(node, ast.Import) and any(a.name.startswith("plan") for a in node.names))
        )
    ]
    assert not plan_imports, f"pipeline/qc_local.py must not import plan.* directly: lines {plan_imports}"
    qc_strings = repo_ast_cache.string_constants(qc_tree)
    assert not any("IraqPass" in s or "عراق باس" in s for s in qc_strings)
    assert "_FIT_WIDTH_PENDING_WAVE_EXEMPT_LINES" not in repo_ast_cache.names_used(qc_tree)
    assert not hasattr(qc_local, "_FIT_WIDTH_PENDING_WAVE_EXEMPT_LINES")
    for dead_sym in (
        "_is_receiver_only_mutator_stmt",
        "_audit_manifest_series_reuse",
        "_normalize_wikimedia_series_stem",
        "ROOT_TEST_SUITES",
        "THUMBNAIL_DIMENSIONS",
        "EXPORT_QC_PROFILES",
    ):
        assert not hasattr(qc_local, dead_sym), f"Dead symbol still exported on qc_local: {dead_sym}"
    for dead_helper in ("cine_cued", "cine_graph", "cine_linear"):
        assert dead_helper not in qc_delivery._PRODUCTION_PACING_HELPERS
    assert len(media_selector._MEDIA_PROVIDER_SPECS) >= 10
    assert callable(common.ffprobe_typed) and callable(audio_master.probe_media_duration)
    proc = subprocess.run(
        [
            sys.executable,
            "-c",
            "import sys; import pipeline.common, pipeline.episode, pipeline.qc_core, pipeline.qc_local; "
            "assert 'manim' not in sys.modules, 'manim unexpectedly imported'",
        ],
        cwd=str(REPO_ROOT),
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )
    assert proc.returncode == 0, f"Headless pipeline import failed: {proc.stderr}"


_CANONICAL_TEST_FILES = {
    "conftest.py",
    "test_suite_chapters_shots.py",
    "test_suite_components.py",
    "test_suite_media_thumbnails.py",
    "test_suite_pipeline_build.py",
    "test_suite_qc_perf_security.py",
}


_LIVE_REPO_PATH_ROOTS = frozenset(
    {
        "REPO_ROOT",
        "EPISODE_DIR",
        "CAPTIONS_DIR",
        "PLAN_DIR",
        "CHAPTERS_DIR",
        "ASSETS_DIR",
        "BRAND_DIR",
        "PEOPLE_DIR",
        "PIPELINE_DIR",
        "COMPONENTS_DIR",
        "WORKFLOWS_DIR",
        "TESTS_DIR",
    }
)
_TMP_PATH_ROOTS = frozenset(
    {
        "tmp_path",
        "tmp_dir",
        "dest",
        "syn_ep",
        "syn_meta_ep",
        "tmp_ep",
        "out_dir",
        "pkg_allow_out",
        "pkg_multi_out",
        "fake_repo",
        "fake_root",
    }
)
_BANNED_SHARED_HELPER_PREFIXES = (
    "_load_badges",
    "_base_manifest_entry",
    "_make_manifest_entry",
    "_make_preflight_test_entries",
    "_make_canonical_entry",
    "_setup_ai_8k_manifest",
)


def _expr_uses_any_name(expr, names: set[str] | frozenset[str]) -> bool:
    return any(isinstance(sub, ast.Name) and sub.id in names for sub in ast.walk(expr))


def _expr_is_live_repo_path(expr, live_vars: set[str]) -> bool:
    if _expr_uses_any_name(expr, _TMP_PATH_ROOTS):
        return False
    if _expr_uses_any_name(expr, _LIVE_REPO_PATH_ROOTS | live_vars):
        return True
    return any(
        isinstance(sub, ast.Call)
        and isinstance(sub.func, ast.Name)
        and sub.func.id == "Path"
        and any(isinstance(a, ast.Name) and a.id == "__file__" for a in sub.args)
        for sub in ast.walk(expr)
    )


def _expr_targets_py_file(expr) -> bool:
    return any(
        isinstance(sub, ast.Constant) and isinstance(sub.value, str) and sub.value.endswith(".py")
        for sub in ast.walk(expr)
    )


class _TestSuiteHygieneVisitor(ast.NodeVisitor):
    """Single-pass AST visitor enforcing test-suite hygiene rules per file without nested ast.walk loops."""

    def __init__(self, fname: str, *, stale_token: str, wave_re) -> None:
        self.fname = fname
        self.is_conftest = fname == "conftest.py"
        self.stale_token = stale_token
        self.wave_re = wave_re
        self.violations: list[str] = []
        self._scope_stack: list[tuple[set[str], set[str]]] = []
        self._assert_depth = 0

    def _check_docstring(self, node: ast.AST) -> None:
        doc = ast.get_docstring(node, clean=False)
        if doc:
            lineno = getattr(node, "lineno", 1)
            if self.stale_token in doc:
                self.violations.append(f"{self.fname}:{lineno} stale {self.stale_token!r} in docstring")
            if self.wave_re.search(doc):
                self.violations.append(f"{self.fname}:{lineno} stale Wave marker in docstring")

    def visit_Module(self, node: ast.Module) -> None:
        self._check_docstring(node)
        self.generic_visit(node)

    def visit_ClassDef(self, node: ast.ClassDef) -> None:
        self._check_docstring(node)
        self.generic_visit(node)

    def _visit_func(self, node: ast.FunctionDef | ast.AsyncFunctionDef) -> None:
        self._check_docstring(node)
        if node.name.startswith("test_wave"):
            self.violations.append(f"{self.fname}:{node.lineno} wave-named test function {node.name!r}")
        if not self.is_conftest and node.name.startswith(_BANNED_SHARED_HELPER_PREFIXES):
            self.violations.append(
                f"{self.fname}:{node.lineno} duplicate shared test helper {node.name!r} outside conftest.py"
            )
        if self.is_conftest:
            self.generic_visit(node)
            return
        self._scope_stack.append((set(), set()))
        try:
            self.generic_visit(node)
        finally:
            self._scope_stack.pop()

    visit_FunctionDef = _visit_func
    visit_AsyncFunctionDef = _visit_func

    def visit_For(self, node: ast.For) -> None:
        if self._scope_stack and isinstance(node.target, ast.Name):
            live_vars = self._scope_stack[-1][0]
            if _expr_is_live_repo_path(node.iter, live_vars):
                live_vars.add(node.target.id)
        self.generic_visit(node)

    def visit_Assign(self, node: ast.Assign) -> None:
        if self._scope_stack:
            live_vars, py_src_vars = self._scope_stack[-1]
            if _expr_is_live_repo_path(node.value, live_vars):
                live_vars.update(t.id for t in node.targets if isinstance(t, ast.Name))
            if isinstance(node.value, ast.Call) and isinstance(node.value.func, ast.Attribute):
                attr = node.value.func.attr
                if attr in ("get_source", "get_source_lower", "getsource"):
                    py_src_vars.update(t.id for t in node.targets if isinstance(t, ast.Name))
                elif attr == "get_source_and_tree":
                    py_src_vars.update(
                        t.elts[0].id
                        for t in node.targets
                        if isinstance(t, ast.Tuple) and t.elts and isinstance(t.elts[0], ast.Name)
                    )
                elif (
                    attr == "read_text"
                    and _expr_targets_py_file(node.value.func.value)
                    and _expr_is_live_repo_path(node.value.func.value, live_vars)
                ) or (attr == "get_text" and node.value.args and _expr_targets_py_file(node.value.args[0])):
                    py_src_vars.update(t.id for t in node.targets if isinstance(t, ast.Name))
        self.generic_visit(node)

    def visit_Call(self, node: ast.Call) -> None:
        if not self.is_conftest and isinstance(node.func, ast.Attribute):
            attr = node.func.attr
            if isinstance(node.func.value, ast.Name):
                recv_id = node.func.value.id
                if recv_id == "pytest" and attr in ("importorskip", "skip"):
                    self.violations.append(f"{self.fname}:{node.lineno} raw pytest.{attr} outside conftest.py")
                elif recv_id == "ast" and attr == "get_source_segment":
                    self.violations.append(
                        f"{self.fname}:{node.lineno} ast.get_source_segment()"
                        " source-scraping bypass outside conftest.py"
                    )
                elif recv_id == "ast" and attr == "unparse":
                    self.violations.append(
                        f"{self.fname}:{node.lineno} brittle ast.unparse() source check outside conftest.py"
                    )
                elif (
                    recv_id == "ast"
                    and attr == "parse"
                    and node.args
                    and any(
                        isinstance(sub, ast.Attribute) and sub.attr == "read_text" for sub in ast.walk(node.args[0])
                    )
                ):
                    self.violations.append(
                        f"{self.fname}:{node.lineno} uncached live-repo ast.parse(...read_text...) outside conftest.py"
                    )
            if (
                attr == "read_text"
                and self._scope_stack
                and _expr_is_live_repo_path(node.func.value, self._scope_stack[-1][0])
            ):
                self.violations.append(
                    f"{self.fname}:{node.lineno} uncached live-repo .read_text() outside conftest.py"
                )
        self.generic_visit(node)

    def visit_Assert(self, node: ast.Assert) -> None:
        self._assert_depth += 1
        try:
            self.generic_visit(node)
        finally:
            self._assert_depth -= 1

    def visit_Compare(self, node: ast.Compare) -> None:
        if (
            self._assert_depth > 0
            and self._scope_stack
            and any(isinstance(op, (ast.In, ast.NotIn)) for op in node.ops)
            and isinstance(node.left, (ast.Constant, ast.JoinedStr))
            and (not isinstance(node.left, ast.Constant) or isinstance(node.left.value, str))
        ):
            live_vars, py_src_vars = self._scope_stack[-1]
            for comp in node.comparators:
                is_py_src = (isinstance(comp, ast.Name) and comp.id in py_src_vars) or (
                    isinstance(comp, ast.Call)
                    and isinstance(comp.func, ast.Attribute)
                    and (
                        comp.func.attr in ("get_source", "get_source_lower", "getsource")
                        or (
                            comp.func.attr == "read_text"
                            and _expr_targets_py_file(comp.func.value)
                            and _expr_is_live_repo_path(comp.func.value, live_vars)
                        )
                    )
                )
                if is_py_src:
                    self.violations.append(
                        f"{self.fname}:{node.lineno} literal substring assertion"
                        " on production Python source outside conftest.py"
                    )
        self.generic_visit(node)


def _audit_test_suite_hygiene_sources(file_map: dict, *, stale_token: str, wave_re) -> list[str]:
    """Audit test file sources/ASTs in one AST pass per file for canonical files, raw skips, cached reads, and scraping.
    """
    import tokenize

    violations: list[str] = []
    if len(file_map) > 6 or set(file_map.keys()) != _CANONICAL_TEST_FILES:
        extra = sorted(set(file_map.keys()) - _CANONICAL_TEST_FILES)
        violations.append(
            f"tests/ must contain strictly the 6 canonical .py files (got {len(file_map)}, extra={extra})"
        )
    for fname, (src, tree) in sorted(file_map.items()):
        visitor = _TestSuiteHygieneVisitor(fname, stale_token=stale_token, wave_re=wave_re)
        visitor.visit(tree)
        violations.extend(visitor.violations)
        has_suspect_comment = any(
            "#" in line and (stale_token in line[line.index("#") :] or wave_re.search(line[line.index("#") :]))
            for line in src.splitlines()
        )
        if has_suspect_comment:
            for tok in tokenize.generate_tokens(io.StringIO(src).readline):
                if tok.type == tokenize.COMMENT:
                    if stale_token in tok.string:
                        violations.append(f"{fname}:{tok.start[0]} stale {stale_token!r} in comment")
                    if wave_re.search(tok.string):
                        violations.append(f"{fname}:{tok.start[0]} stale Wave marker in comment")
    return violations


def test_local_test_suite_hygiene_guard(repo_ast_cache):
    """Fast local guard enforcing canonical test files, zero raw skips, cached reads, and behavioral AST hygiene."""
    stale_token = "template" + "/"
    wave_re = re.compile(r"\bWave\s*(?:\d+[A-Za-z0-9\-]*|[A-Z]\d+[A-Za-z0-9\-]*)\b", re.IGNORECASE)
    live_map = {p.name: repo_ast_cache.get_source_and_tree(p) for p in sorted((REPO_ROOT / "tests").glob("*.py"))}
    live_violations = _audit_test_suite_hygiene_sources(live_map, stale_token=stale_token, wave_re=wave_re)
    assert not live_violations, "Test-suite hygiene violations:\n" + "\n".join(live_violations)
    bad_src = (
        f'"""Legacy {stale_token}brand helper for W' + 'ave 99A."""\n'
        f"# stale {stale_token} and W" + "ave 42B comment\n"
        "def _load_badges_for_bidi_tests():\n    return None\n"
        "def _base_manifest_entry():\n    return {}\n"
        "def test_wave99_bad(repo_ast_cache):\n"
        '    pytest.importorskip("PIL.Image")\n    pytest.skip("raw skip")\n'
        '    ast.parse(Path("foo.py").read_text(encoding="utf-8"))\n'
        '    mk = (REPO_ROOT / "Makefile").read_text(encoding="utf-8")\n'
        '    src = repo_ast_cache.get_source(REPO_ROOT / "pipeline" / "qc_local.py")\n'
        '    seg = ast.get_source_segment(src, ast.parse("x = 1"))\n'
        '    unp = ast.unparse(ast.parse("x = 1"))\n'
        '    assert "foo" in src and mk and seg is not None and unp\n'
    )
    empty_mod = ast.Module(body=[], type_ignores=[])
    bad_map = {
        **{k: ("", empty_mod) for k in _CANONICAL_TEST_FILES},
        "test_suite_extra_bloat.py": (bad_src, ast.parse(bad_src, filename="test_suite_extra_bloat.py")),
    }
    bad_violations = "\n".join(_audit_test_suite_hygiene_sources(bad_map, stale_token=stale_token, wave_re=wave_re))
    for expected in (
        "strictly the 6 canonical .py files",
        "wave-named test function",
        "raw pytest.importorskip outside conftest.py",
        "raw pytest.skip outside conftest.py",
        "ast.get_source_segment() source-scraping bypass outside conftest.py",
        "brittle ast.unparse() source check outside conftest.py",
        "uncached live-repo ast.parse(...read_text...) outside conftest.py",
        "uncached live-repo .read_text() outside conftest.py",
        "literal substring assertion on production Python source outside conftest.py",
        "duplicate shared test helper '_load_badges_for_bidi_tests' outside conftest.py",
        "duplicate shared test helper '_base_manifest_entry' outside conftest.py",
        f"stale {stale_token!r} in docstring",
        f"stale {stale_token!r} in comment",
        "stale Wave marker in docstring",
        "stale Wave marker in comment",
    ):
        assert expected in bad_violations, f"Missing expected hygiene violation {expected!r} in:\n{bad_violations}"


def test_scene_fact_parity_and_non_paragraph_newline_qc_gate(
    tmp_path: Path, live_episode_facts_audit, live_editorial_bidi_audit
):
    """Scene-fact parity & non-paragraph newline gates pass live repo and fail on all 6 contradiction patterns."""
    assert live_episode_facts_audit["ok"] is True
    assert live_editorial_bidi_audit["ok"] is True
    demo = tmp_path / "videos" / "parity_demo"
    (demo / "chapters").mkdir(parents=True)
    bad_shot = (
        "from episode_facts import HUNDRED_DAY_PLAN_AR\n"
        "class S114HundredDayPlan:\n"
        "    def construct(self):\n"
        '        a = "15 تشرين الأول 2026"\n'
        '        b = "أساس الحساب يختلف كلياً بين النسبتين"\n'
        '        c = ("مظهر محمد صالح", "المستشار الاقتصادي لرئيس الوزراء")\n'
        '        d = "من 100 · 197 اقتصادا"\n'
        "class S109JordanOneEntity:\n"
        "    def construct(self):\n"
        '        a = "تحويل الاتصالات"\n'
        '        b = "وزارة الاقتصاد الرقمي"\n'
        "class S42VoteFirstMinister:\n"
        "    def construct(self):\n"
        '        lbl = _ar_scaled("محمد الدراجي\\nأول وزير للاقتصاد الرقمي", size=30)\n'
        '        para = ar_paragraph("سطر أول\\nسطر ثاني")\n'
    )
    (demo / "chapters" / "shots01_bad.py").write_text(bad_shot, encoding="utf-8")
    facts_res = qc_local.check_episode_facts_caveats(demo, repo_root=tmp_path)
    facts_str = "\n".join(facts_res["violations"])
    assert facts_res["ok"] is False
    for tok in (
        "mismatched 100-day plan",
        "يختلف كلياً",
        "المستشار الاقتصادي",
        "Jordan former",
        "Jordan current",
        "missing tanween",
    ):
        assert tok in facts_str, f"Expected {tok!r} in {facts_str}"
    bidi_res = qc_local.audit_episode_editorial_and_bidi_hygiene(demo, repo_root=tmp_path)
    bidi_str = "\n".join(bidi_res["violations"])
    assert bidi_res["ok"] is False and "_ar_scaled" in bidi_str and "ar_paragraph" not in bidi_str


def test_nine_shot_fact_parity_rules_positive_and_negative(tmp_path: Path, live_episode_facts_audit, write_files):
    """All nine audited shot fact-parity rules and S29 plate ban pass compliant scenes and catch regressions."""
    assert live_episode_facts_audit["ok"] is True
    good_src = "\n".join(
        [
            "from episode_facts import (BUDGET_2027_UNVOTED_SHORT_AR, DIRECTORATE_MERGED_OPTION_AR, "
            "DIRECTORATE_STANDALONE_OPTION_AR, DISPUTE_MECHANISM_CAVEAT_AR, ESIGN_INSTRUCTIONS_ISSUER_AR, "
            "JORDAN_CURRENT_MINISTRY_NAME_AR, JORDAN_FORMER_MINISTRY_NAME_AR, JORDAN_TRC_CAVEAT_AR, "
            "MINISTRY_GROUP_MONEY_SERVICES_AR, PARLIAMENT_VOTE_DATE_AR, PROFIT_TAX_MARGIN_SCENARIO_FULL_AR, "
            "STUDY_START_APPROX_DATE_AR, VERDICT_NO_ANNOUNCED_COST_AR, VERDICT_NO_SETTLED_AUTHORITY_AR)",
            'class S29TheMath:\n    def construct(self): x = ("card_laptop.jpg", PROFIT_TAX_MARGIN_SCENARIO_FULL_AR)',
            "class S37Timeline:\n    def construct(self): x = (STUDY_START_APPROX_DATE_AR, PARLIAMENT_VOTE_DATE_AR)",
            "class S53EBudgetSessionDates:\n    def construct(self): x = BUDGET_2027_UNVOTED_SHORT_AR",
            "class S55SevenDirectorates:\n    def construct(self): x = MINISTRY_GROUP_MONEY_SERVICES_AR",
            "class S60StandaloneOrMerged:\n"
            "    def construct(self): x = (DIRECTORATE_STANDALONE_OPTION_AR, DIRECTORATE_MERGED_OPTION_AR)",
            "class S83NoDisputeMechanism:\n    def construct(self): x = DISPUTE_MECHANISM_CAVEAT_AR",
            "class S98Instructions2025:\n    def construct(self): x = ESIGN_INSTRUCTIONS_ISSUER_AR",
            "class S109JordanOneEntity:\n"
            "    def construct(self): x = (JORDAN_FORMER_MINISTRY_NAME_AR, JORDAN_CURRENT_MINISTRY_NAME_AR, "
            "JORDAN_TRC_CAVEAT_AR)",
            "class S122Verdict:\n"
            "    def construct(self): x = (VERDICT_NO_ANNOUNCED_COST_AR, VERDICT_NO_SETTLED_AUTHORITY_AR)",
        ]
    )
    bad_src = "\n".join(
        [
            "from episode_facts import CANONICAL_MINISTRY_NAME_AR",
            'class S29TheMath:\n    def construct(self): x = ("kirkuk_bazaar.jpg", "ضريبة الأرباح الواقعية")',
            'class S37Timeline:\n    def construct(self): x = ("أيار 2025", "تشرين 2026")',
            'class S53EBudgetSessionDates:\n    def construct(self): x = "مسودة غير مصوتة"',
            'class S55SevenDirectorates:\n    def construct(self): x = "المالية"',
            'class S60StandaloneOrMerged:\n'
            '    def construct(self): x = ("جهات قائمة", "الذكاء والأمن السيبراني", "البيانات والابتكار")',
            'class S83NoDisputeMechanism:\n    def construct(self): x = "بلا مسار تحكيم"',
            'class S98Instructions2025:\n    def construct(self): x = "تعليمات · أيار 2025"',
            'class S109JordanOneEntity:\n'
            '    def construct(self): x = ("وزارة الاتصالات وتكنولوجيا المعلومات", "وزارة الاقتصاد الرقمي والريادة")',
            'class S122Verdict:\n    def construct(self): x = ("بلا ميزانية", "بلا صلاحيات")',
        ]
    )
    write_files(
        {
            "videos/parity_nine_good/chapters/shots01_good.py": good_src,
            "videos/parity_nine_bad/chapters/shots01_bad.py": bad_src,
        }
    )
    good_res = qc_local.check_episode_facts_caveats(tmp_path / "videos" / "parity_nine_good", repo_root=tmp_path)
    assert good_res["ok"] is True and good_res["violations"] == [], good_res["violations"]
    assert_audit_violations(
        qc_local.check_episode_facts_caveats(tmp_path / "videos" / "parity_nine_bad", repo_root=tmp_path),
        "kirkuk_bazaar.jpg",
        "hypothetical margin scenario",
        "study start as unverified/approximate",
        "ambiguous parliament vote date",
        "ungrammatical Arabic",
        "S53EBudgetSessionDates",
        "فلوس وخدمات",
        "S60StandaloneOrMerged",
        "S83NoDisputeMechanism",
        "S98Instructions2025",
        "independent TRC caveat",
        "بلا ميزانية",
        "بلا صلاحيات",
    )


def test_driver_word_cues_srt_drift_and_inter_shot_span_floor(tmp_path: Path):
    """_audit_driver_word_cues enforces provisional-to-SRT drift bounds and minimum inter-shot token span floor."""
    ep = tmp_path / "videos" / "drift_demo"
    (ep / "chapters").mkdir(parents=True)
    (ep / "captions").mkdir(parents=True)
    vocab = [
        "بغداد",
        "البصرة",
        "الموصل",
        "أربيل",
        "النجف",
        "كربلاء",
        "الأنبار",
        "ديالى",
        "بابل",
        "واسط",
        "ميسان",
        "ذي",
        "قار",
        "المثنى",
        "القادسية",
        "كركوك",
        "نينوى",
        "صلاح",
        "الدين",
        "السليمانية",
    ]
    text = " ".join(vocab)
    (ep / "script.txt").write_text(text + "\n", encoding="utf-8")
    (ep / "script_segments.json").write_text(
        json.dumps({"segments": [{"segment_id": "seg_0001", "chapter": 1, "ar": text}]}, ensure_ascii=False),
        encoding="utf-8",
    )
    (ep / "captions" / "captions.ar.srt").write_text(f"1\n00:00:00,000 --> 00:00:20,000\n{text}\n", encoding="utf-8")
    # Good: >= 5 token inter-shot span and provisional timestamps matching SRT
    (ep / "chapters" / "drivers.py").write_text(
        'CH01_WORD_CUES = [("s01.a", "بغداد", 0.0), ("s02.a", "ميسان", 10.0)]\n'
        "class Chapter01:\n    SHOTS = (_s01.S01A, _s01.S02B)\n",
        encoding="utf-8",
    )
    assert qc_delivery._audit_driver_word_cues(ep, "videos/drift_demo")["ok"] is True
    # Bad: provisional timestamp drifts > 3.0s from SRT AND inter-shot span is only 3 tokens (< 5 floor)
    (ep / "chapters" / "drivers.py").write_text(
        'CH01_WORD_CUES = [("s01.a", "بغداد", 0.0), ("s02.a", "أربيل", 12.0)]\n'
        "class Chapter01:\n    SHOTS = (_s01.S01A, _s01.S02B)\n",
        encoding="utf-8",
    )
    bad = qc_delivery._audit_driver_word_cues(ep, "videos/drift_demo")
    bad_str = "\n".join(bad["violations"])
    assert bad["ok"] is False and "drifts" in bad_str and "token floor" in bad_str


def test_audit_sources_export_passes_episode_verification_log_flag(tmp_path: Path):
    """_audit_sources_export passes --episode and --log when configured log exists, and skips --log when absent."""
    (tmp_path / "pipeline").mkdir(parents=True)
    (tmp_path / "pipeline" / "sources_tool.py").write_text("# stub\n", encoding="utf-8")
    ep = tmp_path / "videos" / "demo-ep"
    ep.mkdir(parents=True)
    log_file = ep / "verification-demo.md"
    log_file.write_text("# log\n", encoding="utf-8")
    (ep / "episode.json").write_text(json.dumps({"verification": {"log_filename": log_file.name}}), encoding="utf-8")
    calls: list[list[str]] = []

    def _runner(sub_args, *, root, tool_path):
        calls.append(list(sub_args))
        if sub_args and sub_args[0] == "export-youtube":
            return 0, "https://example.org/deep/article\n", ""
        return 0, "OK\n", ""

    res_with_log = qc_delivery._audit_sources_export(tmp_path, strict_lint=True, sources_runner=_runner, episode_dir=ep)
    assert res_with_log["ok"] is True
    assert ["lint", "--episode", "demo-ep", "--log", str(log_file)] in calls
    calls.clear()
    log_file.unlink()
    res_no_log = qc_delivery._audit_sources_export(tmp_path, strict_lint=True, sources_runner=_runner, episode_dir=ep)
    assert res_no_log["ok"] is True
    assert ["lint"] in calls


@pytest.mark.requires_pyav
def test_vmaf_phone_model_live_libavfilter_execution(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    """Verify measure_video_vmaf phone-model filtergraph parses and scores higher in live libavfilter."""
    import ctypes
    import av

    libs = list(Path(av.__file__).resolve().parent.parent.glob("av.libs/libavfilter*"))
    assert libs, "Bundled libavfilter shared library expected when requires_pyav passes"
    lib = ctypes.CDLL(str(libs[0]))
    lib.avfilter_graph_alloc.restype = ctypes.c_void_p
    lib.avfilter_graph_free.argtypes = [ctypes.POINTER(ctypes.c_void_p)]
    lib.avfilter_graph_parse2.argtypes = [
        ctypes.c_void_p,
        ctypes.c_char_p,
        ctypes.POINTER(ctypes.c_void_p),
        ctypes.POINTER(ctypes.c_void_p),
    ]
    lib.avfilter_graph_parse2.restype = ctypes.c_int
    lib.avfilter_graph_config.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
    lib.avfilter_graph_config.restype = ctypes.c_int
    lib.avfilter_graph_request_oldest.argtypes = [ctypes.c_void_p]
    lib.avfilter_graph_request_oldest.restype = ctypes.c_int
    dist, ref = tmp_path / "dist.mp4", tmp_path / "ref.mp4"
    dist.write_bytes(b"ftyp")
    ref.write_bytes(b"ftyp")
    monkeypatch.setattr(qc_local, "ffmpeg_supports_libvmaf", lambda **_kw: True)

    def _run_in_libavfilter(argv, **_kw):
        lavfi = argv[argv.index("-lavfi") + 1]
        assert "scale2ref=flags=bicubic" in lavfi and "settb=AVTB" in lavfi
        vmaf_part = lavfi.rsplit("[dist][ref]", 1)[1]
        desc = (
            "testsrc=size=160x90:rate=30:duration=0.15,format=yuv420p,split[ref][dist0];"
            "[dist0]gblur=sigma=2[dist];"
            f"[dist][ref]{vmaf_part},nullsink"
        )
        g = ctypes.c_void_p(lib.avfilter_graph_alloc())
        ins, outs = ctypes.c_void_p(), ctypes.c_void_p()
        assert lib.avfilter_graph_parse2(g, desc.encode("utf-8"), ctypes.byref(ins), ctypes.byref(outs)) == 0
        assert lib.avfilter_graph_config(g, None) == 0
        while lib.avfilter_graph_request_oldest(g) >= 0:
            pass
        lib.avfilter_graph_free(ctypes.byref(g))
        return types.SimpleNamespace(returncode=0, stdout="", stderr="")

    monkeypatch.setattr(qc_local, "_common_run_subprocess", _run_in_libavfilter)
    base = qc_local.measure_video_vmaf(dist, ref, model="vmaf_v0.6.1", phone_model=False)
    phone = qc_local.measure_video_vmaf(dist, ref, model="vmaf_v0.6.1", phone_model=True)
    assert base["score"] is not None and phone["score"] is not None
    assert phone["score"] > base["score"]
    assert json.dumps({"base": base["score"], "phone": phone["score"]})


@pytest.mark.requires_pil
def test_clip_qc_disk_cache_invalidation_and_pil_fast_path(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    """Verify _scan_clips_pngs_parallel disk cache hit/invalidation and PIL visual QC fast path."""
    from PIL import Image, ImageDraw

    clips = [tmp_path / "c1.png", tmp_path / "c2.png"]
    for idx, p in enumerate(clips):
        im = Image.new("RGB", (160, 90), (14, 18, 36))
        draw = ImageDraw.Draw(im)
        draw.rectangle((30, 20, 120, 68), fill=(220 - idx * 20, 210, 240))
        im.save(p)
    cache_file = tmp_path / "build" / "qc_clip_visual_cache.json"
    calls: list[str] = []
    orig_inspect = qc_local._inspect_clip_png_single_pass

    def _counting_inspect(png_path, **kw):
        calls.append(Path(png_path).name)
        return orig_inspect(png_path, **kw)

    monkeypatch.setattr(qc_visual, "_inspect_clip_png_single_pass", _counting_inspect)
    kw = dict(
        expected_size=(160, 90),
        check_flat_background=True,
        include_visual_qc=True,
        check_cicp=False,
        max_workers=1,
        cache_path=cache_file,
    )
    res1 = qc_local._scan_clips_pngs_parallel(clips, **kw)
    assert sorted(calls) == ["c1.png", "c2.png"] and cache_file.is_file()
    calls.clear()
    res2 = qc_local._scan_clips_pngs_parallel(clips, **kw)
    assert calls == [] and res2[clips[0]][0]["visual_qc"] == res1[clips[0]][0]["visual_qc"]
    # Mutate only c1.png -> only c1.png is re-scanned
    im_mod = Image.new("RGB", (160, 90), (14, 18, 36))
    ImageDraw.Draw(im_mod).rectangle((40, 25, 110, 60), fill=(250, 245, 220))
    im_mod.save(clips[0])
    st = clips[0].stat()
    os.utime(clips[0], ns=(st.st_atime_ns, st.st_mtime_ns + 1_000_000))
    res3 = qc_local._scan_clips_pngs_parallel(clips, **kw)
    assert calls == ["c1.png"] and res3[clips[0]][0]["visual_qc"] is not None
    # Option change invalidates cache entries cleanly
    calls.clear()
    qc_local._scan_clips_pngs_parallel(clips, **{**kw, "include_visual_qc": False})
    assert sorted(calls) == ["c1.png", "c2.png"]


def test_portrait_layout_single_pass_ast_and_icon_index_zero_stat(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, write_files
):
    """Verify single-pass _audit_portrait_shots_layout (no ast.walk) and zero-is_file icon discovery."""
    from pipeline import build_video

    ep = tmp_path / "videos" / "demo"
    write_files(
        {
            "videos/demo/chapters/ch01_demo.py": (
                "def _boxless_portrait():\n    pass\n\n"
                "class S01Bad:\n    def construct(self):\n        _boxless_portrait()\n"
                "        framed_portrait_clean('a')\n\n"
                "class S02Short:\n    def construct(self):\n        framed_portrait_clean('b', height=3.2)\n\n"
                "class S03Multi:\n    def construct(self):\n        framed_portrait_clean('a', height=3.0)\n"
                "        framed_portrait_clean('b', height=3.0)\n"
            )
        }
    )
    walk_calls, orig_walk = [0], ast.walk
    monkeypatch.setattr(ast, "walk", lambda node: (walk_calls.__setitem__(0, walk_calls[0] + 1), orig_walk(node))[1])
    hits = qc_visual._audit_portrait_shots_layout(ep, min_single_speaker_height=4.8)
    assert walk_calls[0] == 0 and len(hits) == 4
    assert any("_boxless_portrait` defined" in h for h in hits) and any("_boxless_portrait` called" in h for h in hits)
    assert any("(S01Bad)" in h and "omits explicit height=" in h for h in hits) and any(
        "(S02Short)" in h and "height=3.20 < 4.80" in h for h in hits
    )
    write_files(
        {
            "assets/icons/bootstrap/bank.svg": "<svg/>",
            "assets/icons/brands/zain.png": b"\x89PNG\r\n\x1a\n",
            "videos/demo/chapters/ch01_demo.py": (
                "ICONS = ['bank', 'brands/zain', 'assets/icons/bootstrap/bank.svg', 'missing_icon']\n"
            ),
        }
    )
    build_video._ICONS_DIR_INDEX_CACHE.clear()
    build_video._EPISODE_REFERENCED_ICONS_CACHE.clear()
    orig_is_file, icon_is_file_calls = Path.is_file, [0]
    monkeypatch.setattr(
        Path,
        "is_file",
        lambda self: (
            icon_is_file_calls.__setitem__(0, icon_is_file_calls[0] + int("assets/icons" in self.as_posix())),
            orig_is_file(self),
        )[1],
    )
    found = build_video._discover_episode_referenced_icon_files(tmp_path, ep)
    assert icon_is_file_calls[0] == 0
    assert found == (
        ("assets/icons/bootstrap/bank.svg", tmp_path / "assets" / "icons" / "bootstrap" / "bank.svg"),
        ("assets/icons/brands/zain.png", tmp_path / "assets" / "icons" / "brands" / "zain.png"),
    )


@pytest.mark.requires_pil
@pytest.mark.requires_numpy
def test_clip_backdrop_gates_and_manifest_exif_provenance(tmp_path: Path):
    """Verify clip luminance/entropy/border_std gates and manifest EXIF/border/PII provenance checks."""
    from PIL import Image as pil_image

    clips_dir = tmp_path / "ep" / "clips"
    clips_dir.mkdir(parents=True)
    dark_png = clips_dir / "ch01_S01Dark.png"
    pil_image.new("RGB", (1280, 720), (4, 4, 8)).save(dark_png, format="PNG")
    bm = qc_local._measure_clip_backdrop_metrics_from_image(pil_image.open(dark_png).convert("RGB"))
    assert (
        bm["mean_luminance"] < qc_local.CLIP_MIN_MEAN_LUMINANCE
        and bm["luminance_entropy"] < qc_local.CLIP_MIN_ENTROPY_BITS
        and bm["border_std"] < qc_local.CLIP_MIN_BORDER_STD
    )
    for bad_fields, needle in (
        ({"border_clean": False}, "border_clean=false"),
        ({"pii_clean": False}, "pii_clean=false"),
        ({"safety_clean": False}, "safety_clean=false"),
        ({"vision_semantic_score": 0.12}, "vision_semantic_score="),
    ):
        viols: list[str] = []
        media_selector.audit_manifest_visual_verification(
            {
                "visual_verified": True,
                "screening_method": "verified_photo_v5",
                "screening_notes": "Unique Baghdad civic skyline photograph verified clean",
                **bad_fields,
            },
            "ch01/test.jpg",
            require_provenance=True,
            violations=viols,
        )
        assert any(needle in v for v in viols), f"Expected {needle!r} in {viols}"
    real_dir = tmp_path / "assets" / "real"
    real_dir.mkdir(parents=True)
    rot_jpg = real_dir / "rot.jpg"
    im = pil_image.new("RGB", (64, 48), (60, 90, 120))
    exif = im.getexif()
    exif[274] = 3
    im.save(rot_jpg, format="JPEG", exif=exif.tobytes())
    viols_exif: list[str] = []
    media_selector.validate_manifest_entry_sha256_and_disk_ocr(
        {"path": "rot.jpg", "content_sha256": hashlib.sha256(rot_jpg.read_bytes()).hexdigest()},
        "rot.jpg",
        rel_path_raw="rot.jpg",
        root=tmp_path,
        root_resolved=tmp_path.resolve(),
        require_provenance=True,
        check_disk_ocr=False,
        screen_image_fn=None,
        violations=viols_exif,
    )
    assert any("unnormalized EXIF orientation=3" in v for v in viols_exif), f"Expected EXIF error, got {viols_exif}"


def test_freshness_ast_indexes_top_level_bindings_and_partial_runners(tmp_path: Path, repo_ast_cache):
    """Top-level simple Assign/AnnAssign bindings (including functools.partial) index cleanly without failing closed."""
    helpers_tree = repo_ast_cache.get_tree(REPO_ROOT / "videos" / "iraq-digital-govt" / "chapters" / "_helpers.py")
    idx = qc_local._freshness_index_helper_module(helpers_tree)
    assert idx is not None
    func_dumps, func_refs, other_dump = idx["func_dumps"], idx["func_refs"], idx["other_dump"]
    partials = ("lock_2d_hud", "show_cued", "cine_cued_hud", "cine_graph_hud", "cue_word_timestamps")
    for name in partials:
        assert name in func_dumps and name in func_refs, f"{name} missing from _helpers AST index"
    assert "_cine" in func_refs["cine_cued_hud"] and "_show_shot" in func_refs["show_cued"]
    assert "ch08_10_plate" in func_dumps and "play_pill_rehook" not in func_dumps
    assert all(f"id='{name}'" not in other_dump for name in partials), "partial bindings must not spill into other_dump"
    # Taint propagation through partial binding into transitive callers
    tainted = qc_visual._freshness_expand_tainted({"_cine"}, func_refs)
    assert "cine_cued_hud" in tainted and "cine_graph_hud" in tainted
    assert "show_cued" not in tainted
    # Synthetic helper module: simple Assign/AnnAssign + tuple-const indexed, complex targets stay in other_dump
    synth = "X: int = 1\nY = helper_a(X)\na, b = 1, 2\nobj.attr = 3\ndef helper_a(v): return v\n"
    s_idx = qc_local._freshness_index_helper_module(ast.parse(synth))
    assert s_idx is not None
    assert {"X", "Y", "a", "b", "helper_a"} <= set(s_idx["func_dumps"])
    assert "X" in s_idx["func_refs"]["Y"] and "helper_a" in s_idx["func_refs"]["Y"]
    assert s_idx["other_dump"].count("Assign(") == 1
    # Chapter-level Assign/AnnAssign bindings indexed in _freshness_load_chapter_refs
    ch_file = tmp_path / "shots99_demo.py"
    ch_file.write_text(
        "MY_CONST: int = 42\n"
        "MY_PARTIAL = partial(base_fn, flag=True)\n"
        "class S99Demo:\n"
        "    def construct(self): return MY_PARTIAL(MY_CONST)\n",
        encoding="utf-8",
    )
    ch_info = qc_visual._freshness_load_chapter_refs("shots99_demo.py", ch_file, {})
    assert ch_info is not None
    mod_helpers = ch_info["mod_helper_names"]
    assert "MY_CONST" in mod_helpers and "MY_PARTIAL" in mod_helpers
    assert "base_fn" in mod_helpers["MY_PARTIAL"]


@pytest.mark.requires_pil
def test_pil_only_visual_qc_laplacian_portrait_cache_and_diacritics(monkeypatch: pytest.MonkeyPatch, tmp_path: Path):
    """Verify PIL-only visual QC, Laplacian sharpness, portrait metrics, versioned cache, and diacritics hygiene."""
    from PIL import Image as pil_image, ImageDraw as pil_draw

    monkeypatch.setitem(sys.modules, "numpy", None)
    # 1. Pure-PIL visual QC on a synthetic 320x180 frame with clean spaced interior graphics
    img = pil_image.new("RGB", (320, 180), (14, 17, 26))
    draw = pil_draw.Draw(img)
    for y in range(44, 136, 16):
        draw.rectangle([72, y, 248, y + 6], fill=(235, 225, 210))
    vis_res = qc_local._evaluate_png_visual_qc(img, tmp_path / "sample.png")
    assert vis_res["ok"] is True
    assert vis_res["interior_fg_ratio"] > 0.1
    assert vis_res["tonal_std"] > 10.0
    # 2. Pure-PIL Laplacian variance & portrait metrics
    gray_sharp = pil_image.new("L", (40, 40), 20)
    gdraw = pil_draw.Draw(gray_sharp)
    for y in range(4, 36, 4):
        gdraw.line([(4, y), (36, y)], fill=230, width=1)
    assert qc_local._laplacian_variance_pil(gray_sharp) > 50.0
    portrait_im = pil_image.new("RGB", (256, 384), (24, 30, 46))
    pdraw = pil_draw.Draw(portrait_im)
    pdraw.ellipse([86, 54, 170, 194], fill=(208, 158, 132))
    bg_std, halo, rb_std, skin_rows = qc_local._portrait_compute_metrics_pil(
        portrait_im, portrait_im.convert("L"), 256, 384
    )
    assert bg_std < 5.0 and halo == 0.0 and rb_std >= 0.0 and len(skin_rows) > 30
    # 3. Versioned portrait cache verification (hit on matching version, invalidation on stale version)
    cache_file = tmp_path / "portrait_cache.json"
    qc_local._save_portrait_audit_cache(cache_file, {"p.png": {"sig": "abc", "size": 1, "mtime_ns": 2}})
    loaded, valid = qc_local._load_portrait_audit_cache(cache_file)
    assert valid is True and "p.png" in loaded
    cache_file.write_text('{"version": 999, "entries": {"p.png": {}}}', encoding="utf-8")
    loaded_stale, valid_stale = qc_local._load_portrait_audit_cache(cache_file)
    assert valid_stale is False and loaded_stale == {}
    # 4. Arabic diacritics hygiene
    assert qc_local._check_arabic_diacritics_hygiene("وزارة الاقتصاد الرقمي", "shot:1", check_tatweel=True) == []
    diacritic_hits = qc_local._check_arabic_diacritics_hygiene("وََزارة", "shot:2")
    assert any("duplicate Arabic diacritics" in h for h in diacritic_hits)
    assert any(
        "orphaned Arabic diacritic" in h for h in qc_local._check_arabic_diacritics_hygiene(" \u064eاختبار", "shot:3")
    )
    assert any(
        "tatweel" in h for h in qc_local._check_arabic_diacritics_hygiene("الـعراق", "shot:4", check_tatweel=True)
    )


def test_vmaf_builtin_model_filtergraph_injection_and_protocol_whitelist(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, make_fake_subprocess_run
):
    """Reject filtergraph metacharacters in built-in VMAF model names and enforce -protocol_whitelist file,pipe."""
    d_mp4 = tmp_path / "dist.mp4"
    r_mp4 = tmp_path / "ref.mp4"
    d_mp4.write_bytes(b"mp4")
    r_mp4.write_bytes(b"mp4")
    for payload in (
        "vmaf_v0.6.1:log_path=/tmp/pwn.json",
        "vmaf_v0.6.1';drawtext=text=x",
        "vmaf_v0.6.1;[0:v]null",
        "vmaf v0.6.1",
    ):
        with pytest.raises(ValueError, match="Invalid built-in VMAF model identifier"):
            qc_local.measure_video_vmaf(d_mp4, r_mp4, model=payload)
    captured_cmds: list[list[str]] = []

    def _on_vmaf_call(cmd, **_kw):
        for token in cmd:
            if "log_path=" in token:
                lp = token.split("log_path=", 1)[1].replace("\\:", ":")
                Path(lp).write_text('{"pooled_metrics":{"vmaf":{"mean":97.5}}}', encoding="utf-8")
        return None

    monkeypatch.setattr(qc_local, "ffmpeg_supports_libvmaf", lambda: True)
    monkeypatch.setattr(qc_local, "ffmpeg_supports_xpsnr", lambda: True)
    monkeypatch.setattr(
        qc_local,
        "_common_run_subprocess",
        make_fake_subprocess_run(
            stderr="XPSNR  y: 48.00  u: 50.00  v: 50.00  (minimum: 48.00)",
            record_cmds=captured_cmds,
            on_call=_on_vmaf_call,
        ),
    )
    v_res = qc_local.measure_video_vmaf(d_mp4, r_mp4, model="vmaf_v0.6.1neg")
    x_res = qc_local.measure_video_xpsnr(d_mp4, r_mp4)
    assert v_res["ok"] is True and x_res["ok"] is True
    assert len(captured_cmds) == 2
    for cmd in captured_cmds:
        assert "-protocol_whitelist" in cmd and "file,pipe" in cmd
        lavfi = cmd[cmd.index("-lavfi") + 1]
        assert "settb=AVTB,setpts=PTS-STARTPTS,format=yuv420p" in lavfi
        assert "scale2ref=flags=bicubic[dist][ref]" in lavfi


def test_single_pass_chapter_ast_cache_freshness_dump_cache_and_delivery_reuse(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    """Verify single-pass chapter AST snapshot caching, freshness ast.dump caching, and delivery audit reuse."""
    ch = tmp_path / "shots01_demo.py"
    ch.write_text("from episode_facts import X\nclass S01Demo:\n    def build(self): return 'ok'\n", encoding="utf-8")
    qc_visual._CHAPTER_AST_WALK_CACHE.clear()
    snap1 = qc_local._get_chapter_ast_snapshot(ch)
    snap2 = qc_local._get_chapter_ast_snapshot(ch)
    assert snap1 is snap2 and snap1["imports_facts"] is True and len(snap1["classes"]) == 1
    # ast.dump caching in freshness helper
    qc_visual._FRESHNESS_AST_DUMP_CACHE.clear()
    d1 = qc_visual._freshness_ast_dump_cached(snap1["classes"][0])
    d2 = qc_visual._freshness_ast_dump_cached(snap1["classes"][0])
    assert d1 == d2 and (id(snap1["classes"][0]), False) in qc_visual._FRESHNESS_AST_DUMP_CACHE
    # Precomputed reuse in check_live_delivery_readiness
    ep = tmp_path / "videos" / "demo"
    ep.mkdir(parents=True)
    sentinel_title = {"ok": True, "violations": [], "sentinel": "reused_title"}
    sentinel_manifest = {"ok": True, "status": "PASS", "violations": [], "sentinel": "reused_manifest"}
    monkeypatch.setattr(
        qc_local, "audit_main_title_scale_band", lambda **kw: (_ for _ in ()).throw(AssertionError("should reuse"))
    )
    monkeypatch.setattr(
        qc_local,
        "check_media_manifest_native_resolution",
        lambda **kw: (_ for _ in ()).throw(AssertionError("should reuse")),
    )
    res = qc_local.check_live_delivery_readiness(
        root_dir=tmp_path,
        episode_dir=ep,
        cache=qc_local.DeliveryReadinessCache(
            main_title_scale_band=sentinel_title,
            media_manifest=sentinel_manifest,
            clips_audit={"ok": True, "checked_count": 0, "violations": [], "non_hd_files": []},
            freshness_audit={"ok": True, "violations": []},
            standards_readiness={"ok": True, "violations": []},
            editorial_bidi_hygiene={"ok": True, "violations": []},
            static_ast={"ok": True, "violations": []},
            portraits_audit={"ok": True, "violations": []},
            episode_facts_audit={"ok": True, "violations": []},
            camera_hud_contracts={"ok": True, "violations": []},
        ),
    )
    assert res["checks"]["main_title_scale_band"].get("sentinel") == "reused_title"
    assert res["checks"]["media_manifest_native"].get("sentinel") == "reused_manifest"


def test_three_d_builders_hero_bypass_end_of_shot_pacing_driver_and_loc_desc(tmp_path: Path, write_files):
    """Verify 5 newer 3D builders, hero bypass audit, end-of-shot pacing, driver QC, and localized_description parity.
    """
    from pipeline import localization_and_publish as lap_mod

    words_ar = "كلمة اولى ثانية ثالثة رابعة خامسة سادسة سابعة ثامنة تاسعة عاشرة"
    ep = tmp_path / "videos" / "demo"
    ch_dir = ep / "chapters"
    write_files(
        {
            "videos/demo/chapters/shots01_3d.py": (
                "class S01New3D:\n    def construct(self):\n"
                "        a = block_3d()\n        b = cabinet_3d()\n        c = pedestal_3d()\n"
                "        d = server_rack()\n        e = tower_3d()\n"
                "        lock_2d_hud(self, a, b, c, d, e)\n        _mark_lint_ignore(a)\n"
                "class S02Orphan:\n    def construct(self): pass\n"
            ),
            "videos/demo/script.txt": f"{words_ar}\n",
            "videos/demo/script_segments.json": json.dumps(
                {
                    "timeline_duration_s": 50.0,
                    "gap_s": 0.0,
                    "segments": [{"chapter": 1, "kind": "narration", "ar": words_ar}],
                }
            ),
            "videos/demo/captions/captions.ar.srt": f"1\n00:00:00,000 --> 00:00:10,000\n{words_ar}\n",
            "videos/demo/chapters/drivers.py": (
                'CH01_WORD_CUES = [("s01.a", "كلمة اولى", 0.0), ("s02.a", "ثانية ثالثة", 1.5)]\n'
                "class Chapter01:\n    SHOTS = (S01New3D,)\n"
                '    RETENTION_BEATS = [("s01.missing_key", "hook", "hook")]\n'
                '    CAMERA_FOCUS_PUSHES = {"S01New3D": focus(10, -5, 1.05, 0.5, extra_cues=("s01.bad_extra",))}\n'
            ),
        }
    )
    hud_joined = "\n".join(qc_delivery._audit_chapter_3d_hud_locks(ch_dir, tmp_path))
    assert all(v in hud_joined for v in ("'a'", "'b'", "'c'", "'d'", "'e'"))
    bypass_viols, _ = qc_delivery._audit_hero_lint_ignore_bypasses(ch_dir, tmp_path, strict=True)
    assert any("FrameLinter _mark_lint_ignore(a) bypass on hero assembly" in v for v in bypass_viols)
    drv_res = qc_delivery._audit_driver_word_cues(ep, "videos/demo", strict_orphans=True, strict_micro_shots=True)
    assert_audit_violations(
        drv_res,
        "unknown cue key 's01.missing_key'",
        "unknown extra_cue 's01.bad_extra'",
        "orphan scene class 'S02Orphan'",
        "micro-shot 's1'->'s2'",
    )
    _, pace_viols = qc_delivery._audit_aligned_retention_and_pacing(
        tmp_path, ep, max_focus_desert=35.0, strict_end_of_shot=True
    )
    assert any("aligned focus-push desert" in v for v in pace_viols)
    assert (
        lap_mod.audit_localized_description_parity(
            {
                "localized_description": "Summary text.\n\nChapters\n00:00 Intro\n02:00 Goals\n",
                "chapters_en": [{"timestamp": "00:00"}, {"timestamp": "02:00"}],
            },
            "videos/demo",
        )
        == []
    )
    bad_hits = "\n".join(
        lap_mod.audit_localized_description_parity(
            {
                "localized_description": "### Raw Heading\n00:00 Intro\n09:99 Wrong\n",
                "chapters_en": [{"timestamp": "00:00"}, {"timestamp": "02:00"}],
            },
            "videos/demo",
        )
    )
    assert "raw Markdown formatting" in bad_hits and "chapter timestamps" in bad_hits


def test_manifest_query_stuffing_and_metadata_section_extractor():
    """Verify manifest query-stuffing/boilerplate detector and deduplicated metadata section extractor."""
    from pipeline import localization_and_publish as lap_mod

    viols: list[str] = []
    entries = [
        {"path": "a.jpg", "source_url": "https://ex.com/1", "query": " ".join(f"w{i}" for i in range(20))},
        {"path": "b.jpg", "source_url": "https://ex.com/2", "query": "iraq, baghdad, tech, cloud, digital, ministry"},
        {"path": "c.jpg", "source_url": "https://ex.com/3", "query": "baghdad iraq baghdad iraq skyline"},
        {"path": "d1.jpg", "source_url": "https://ex.com/4", "query": "baghdad modern skyline"},
        {"path": "d2.jpg", "source_url": "https://ex.com/5", "query": "baghdad modern skyline"},
        {"path": "d3.jpg", "source_url": "https://ex.com/6", "query": "baghdad modern skyline"},
        {"path": "d4.jpg", "source_url": "https://ex.com/7", "query": "baghdad modern skyline"},
    ]
    media_selector.audit_manifest_query_stuffing(entries, viols)
    joined = "\n".join(viols)
    assert "a.jpg: query-stuffing detected" in joined
    assert "b.jpg: query-stuffing detected (comma-delimited" in joined
    assert "c.jpg: query-stuffing detected (repeated duplicate" in joined
    assert "repeated boilerplate manifest query across 4 unrelated entries" in joined
    sample_md = "## 3. Description\nLine A\n## 4. Pinned\nLine B\n## 5. Tags\nLine C\n"
    assert "Line A" in lap_mod.extract_metadata_seo_section(sample_md, 3)
    assert "Line B" in lap_mod.extract_metadata_seo_section(sample_md, 4)
    assert "Line C" in lap_mod.extract_metadata_seo_section(sample_md, 5)


def test_momentary_loudness_gate_propagation_qc_and_publish(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, make_mp4_box
):
    """400ms momentary loudness propagates through inspect_export_media and verify_master_export, failing above -6.0
    LUFS and passing when None.
    """
    from pipeline import localization_and_publish as lp

    colr = make_mp4_box(b"colr", b"nclx" + struct.pack(">HHHB", 1, 1, 1, 0))
    moov = make_mp4_box(
        b"moov",
        make_mp4_box(
            b"trak",
            make_mp4_box(
                b"mdia",
                make_mp4_box(b"hdlr", b"\x00" * 8 + b"vide" + b"\x00" * 12)
                + make_mp4_box(
                    b"minf",
                    make_mp4_box(
                        b"stbl",
                        make_mp4_box(
                            b"stsd",
                            struct.pack(">4sI", b"\x00\x00\x00\x00", 1) + make_mp4_box(b"avc1", b"\x00" * 78 + colr),
                        ),
                    ),
                ),
            ),
        ),
    )
    mp4 = tmp_path / "fb_mom.mp4"
    mp4.write_bytes(make_mp4_box(b"ftyp") + moov + make_mp4_box(b"mdat"))
    probe_payload = {
        "streams": [
            {
                "codec_type": "video",
                "codec_name": "h264",
                "codec_tag_string": "avc1",
                "profile": "High",
                "level": 42,
                "field_order": "progressive",
                "pix_fmt": "yuv420p",
                "width": 1920,
                "height": 1080,
                "r_frame_rate": "60/1",
                "avg_frame_rate": "60/1",
                "sample_aspect_ratio": "1:1",
                "display_aspect_ratio": "16:9",
                "chroma_location": "left",
                "color_space": "bt709",
                "color_primaries": "bt709",
                "color_transfer": "bt709",
                "color_range": "tv",
                "bit_rate": "10000000",
                "duration": "12.0",
            },
            {
                "codec_type": "audio",
                "codec_name": "aac",
                "profile": "LC",
                "sample_rate": "48000",
                "channels": 2,
                "bit_rate": "256000",
                "duration": "12.0",
            },
        ],
        "format": {"duration": "12.0", "bit_rate": "10256000", "tags": {}},
    }
    monkeypatch.setattr(qc_local, "_probe_export_streams", lambda *_a, **_kw: probe_payload)
    monkeypatch.setattr(
        qc_local,
        "probe_keyframes",
        lambda *_a, **_kw: {"total_frames": 120, "keyframe_indices": [0, 60], "max_gop_frames": 60},
    )
    monkeypatch.setattr(
        lp,
        "run_subprocess",
        lambda *_a, **_kw: SimpleNamespace(returncode=0, stdout=json.dumps(probe_payload), stderr=""),
    )
    monkeypatch.setattr(
        lp._qc_core,
        "probe_keyframes",
        lambda *_a, **_kw: {"total_frames": 120, "keyframe_indices": [0, 60], "max_gop_frames": 60},
    )
    for mom_val, expect_ok in ((-2.4, False), (None, True)):
        mock_loud = {
            "parsed": True,
            "lufs": -14.0,
            "integrated_lufs": -14.0,
            "lra": 6.0,
            "lra_lu": 6.0,
            "true_peak": -1.5,
            "true_peak_dbtp": -1.5,
            "short_term_max_lufs": -10.5,
            "momentary_max_lufs": mom_val,
            "lra_applicable": True,
            "silence": [],
        }
        monkeypatch.setattr(qc_local, "_core_measure_loudness", lambda *_a, _m=mock_loud, **_kw: _m)
        monkeypatch.setattr(lp._qc_core, "measure_loudness", lambda *_a, _m=mock_loud, **_kw: _m)
        rep_qc = qc_local.inspect_export_media(mp4, profile="facebook-1080p60", check_flash=False, check_c2pa=False)
        assert rep_qc["ok"] is expect_ok
        assert rep_qc["checks"]["audio_loudness"]["actual"]["momentary_max_lufs"] == mom_val
        rep_pub = lp.verify_master_export(mp4, profile="facebook-1080p60")
        assert rep_pub["passed"] is expect_ok
        peak_chk = rep_pub["checks"]["audio_loudness_peak"]
        assert peak_chk["momentary_max_lufs"] == mom_val
        assert peak_chk["max_momentary_lufs"] == -6.0
        assert peak_chk["ok"] is expect_ok
        if not expect_ok:
            assert any("momentary" in v.lower() for v in rep_qc["violations"])
            assert any("momentary" in e.lower() for e in rep_pub["errors"])


@pytest.mark.requires_numpy
def test_flash_screener_60fps_multiframe_ramps_and_safe_fades():
    """O(1)-RAM extremum state machine catches 60fps multi-frame luminance/red ramps while passing <3Hz fades and >=0.80
    bright ripples.
    """
    w, h = 16, 16
    n_pix = w * h

    def _srgb(y: float) -> int:
        return max(
            0, min(255, int(round((12.92 * y if y <= 0.0031308 else 1.055 * (y ** (1.0 / 2.4)) - 0.055) * 255.0)))
        )

    def _tri(n: int, hp: int, lo: float, hi: float) -> list[float]:
        p = 2 * hp
        return [lo + (hi - lo) * ((i % p) / hp if (i % p) <= hp else (p - (i % p)) / hp) for i in range(n)]

    for hp, hi in ((5, 0.4508), (2, 0.1812)):
        res = qc_core.analyze_rgb_frames(
            [bytes([_srgb(y)] * 3 * n_pix) for y in _tri(120, hp, 0.0, hi)], sample_fps=60, width=w, height=h
        )
        assert res["pass"] is False and res["general_flash"]["pass"] is False
    res_red = qc_core.analyze_rgb_frames(
        [bytes([_srgb(r), 0, 0] * n_pix) for r in _tri(120, 3, 0.05, 0.20)], sample_fps=60, width=w, height=h
    )
    assert res_red["pass"] is False and res_red["red_flash"]["pass"] is False
    for hp, lo, hi in ((15, 0.0, 0.50), (3, 0.82, 0.99)):
        assert (
            qc_core.analyze_rgb_frames(
                [bytes([_srgb(y)] * 3 * n_pix) for y in _tri(120, hp, lo, hi)], sample_fps=60, width=w, height=h
            )["pass"]
            is True
        )
    local_frames = []
    for y in _tri(120, 3, 0.0, 0.27):
        val, buf = _srgb(y), bytearray(n_pix * 3)
        for ry in range(4):
            for rx in range(4):
                off = (ry * w + rx) * 3
                buf[off : off + 3] = bytes((val, val, val))
        local_frames.append(bytes(buf))
    res_local = qc_core.analyze_rgb_frames(local_frames, sample_fps=60, width=w, height=h)
    assert res_local["pass"] is False and res_local["localized_block_triggered"] is True


def test_export_qc_cfr_sar_dar_and_chroma_location_gates(make_ffprobe_payload):
    """_check_export_video enforces CFR (r_frame_rate vs avg_frame_rate), SAR 1:1, DAR 16:9, and chroma_location left.
    """
    for prof, args in (
        ("youtube-8k60", (7680, 4320, 186, 80_000_000, True)),
        ("facebook-1080p60", (1920, 1080, 42, 10_000_000, False)),
    ):
        w, h, lvl, br, hevc = args
        ok_rep = qc_local.evaluate_export_media(make_ffprobe_payload(w, h, lvl, br, hevc=hevc), profile=prof)
        assert ok_rep["ok"] is True
        assert all(ok_rep["checks"][k]["ok"] for k in ("video_cfr", "video_sar", "video_dar", "chroma_location"))
        assert ok_rep["metrics"]["sample_aspect_ratio"] == "1:1"
        assert ok_rep["metrics"]["display_aspect_ratio"] == "16:9"
        assert ok_rep["metrics"]["chroma_location"] == "left"
        assert ok_rep["metrics"]["r_fps"] == 60.0 and ok_rep["metrics"]["avg_fps"] == 60.0
        vfr_rep = qc_local.evaluate_export_media(
            make_ffprobe_payload(w, h, lvl, br, hevc=hevc, avg_frame_rate="37/1"), profile=prof
        )
        assert vfr_rep["ok"] is False and vfr_rep["checks"]["video_cfr"]["ok"] is False
        bad_sar = qc_local.evaluate_export_media(
            make_ffprobe_payload(w, h, lvl, br, hevc=hevc, sample_aspect_ratio="4:3"), profile=prof
        )
        assert bad_sar["ok"] is False and bad_sar["checks"]["video_sar"]["ok"] is False
        bad_dar = qc_local.evaluate_export_media(
            make_ffprobe_payload(w, h, lvl, br, hevc=hevc, display_aspect_ratio="64:27"), profile=prof
        )
        assert bad_dar["ok"] is False and bad_dar["checks"]["video_dar"]["ok"] is False
        for bad_chroma in ("center", "", "N/A", None):
            bad_ch = qc_local.evaluate_export_media(
                make_ffprobe_payload(w, h, lvl, br, hevc=hevc, chroma_location=bad_chroma), profile=prof
            )
            assert bad_ch["ok"] is False and bad_ch["checks"]["chroma_location"]["ok"] is False


@pytest.mark.requires_pil
def test_qc_fail_closed_corrupt_png_logo_palette_boilerplate_and_clip_ocr(tmp_path: Path, monkeypatch, write_files):
    """Corrupt PNGs emit explicit decode violations; logo palette forwarding, boilerplate rejection, and clip OCR fail
    closed.
    """
    from PIL import Image as pil_image

    bad_png = tmp_path / "corrupt.png"
    bad_png.write_bytes(b"not-a-valid-png")
    logo_ref = tmp_path / "logo_nobg.png"
    pil_image.new("RGBA", (64, 64), (20, 180, 160, 255)).save(logo_ref)
    meta = {
        "corrupt.png": {
            "source_url": "https://upload.wikimedia.org/wikipedia/commons/a/a1/Ok.png",
            "license": "CC0",
            "attribution": "A",
        }
    }
    p_viols = qc_local._portrait_validate_provenance(bad_png, "corrupt.png", meta, require_dimensions=True)
    assert any("corrupt.png" in v and any(k in v.lower() for k in ("unreadable", "decode", "corrupt")) for v in p_viols)
    fresh_res = qc_local._freshness_evaluate_single_clip(
        bad_png,
        deps={
            "chapter_ts_cache": {},
            "newest_any_chapter": None,
            "chapter_map": {},
            "strict_deps_ts": [],
            "advisory_comp_ts": [],
            "use_git": False,
            "dirty_paths": set(),
        },
        root=tmp_path,
        rel_posix=lambda p: p.name,
        slack=2.0,
        check_palette_ref=logo_ref,
        advisory_newer_counts={},
        cur_ast_cache={},
        hist_ast_cache={},
        clip_sha_cache={},
        precomputed_clip_ts=(1000.0, False),
    )
    assert fresh_res is not None and any(
        any(k in str(r).lower() for k in ("corrupt.png", "decode", "unreadable")) for r in fresh_res[1]
    )
    sample_png = tmp_path / "frame.png"
    pil_image.new("RGB", (320, 180), (15, 25, 35)).save(sample_png)
    captured_palettes, orig_eval = [], qc_local._evaluate_png_visual_qc
    monkeypatch.setattr(
        qc_local,
        "_evaluate_png_visual_qc",
        lambda *a, **kw: (captured_palettes.append(kw.get("logo_reference_palette")), orig_eval(*a, **kw))[1],
    )
    qc_local.audit_rendered_pngs([sample_png], check_logo_palette=True, logo_reference_path=logo_ref)
    assert len(captured_palettes) == 1 and captured_palettes[0] is not None
    bad_viols, good_viols = [], []
    media_selector.audit_manifest_visual_verification(
        {
            "path": "ch02_04/x.jpg",
            "visual_verified": True,
            "screening_method": "visual_inspection_wave63",
            "screening_notes": "ok",
        },
        "ch02_04/x.jpg",
        require_provenance=True,
        violations=bad_viols,
    )
    media_selector.audit_manifest_visual_verification(
        {
            "path": "ch02_04/y.jpg",
            "visual_verified": True,
            "screening_method": "manual_visual_check",
            "screening_notes": "Clean Baghdad skyline 8K plate verified visually.",
            "vision_semantic_score": 0.90,
        },
        "ch02_04/y.jpg",
        require_provenance=True,
        violations=good_viols,
    )
    assert bad_viols and good_viols == []
    ep_dir = tmp_path / "videos" / "demo"
    write_files({"videos/demo/chapters/shots01_demo.py": "class S01Demo:\n    pass\n"})
    (ep_dir / "clips").mkdir(parents=True)
    pil_image.new("RGB", (1280, 720), (18, 28, 38)).save(ep_dir / "clips" / "ch01_S01Demo.png")
    monkeypatch.setattr(
        media_selector,
        "screen_image_for_watermarks_and_logos",
        lambda _p, **_kw: {"passed": False, "score": 0.0, "flags": ["ocr_unavailable"]},
    )
    assert_audit_violations(
        qc_local.audit_clips_directory(ep_dir, repo_root=tmp_path, check_clip_ocr=True), "ocr_unavailable"
    )


def test_freshness_ast_dump_cache_gc_safe_no_id_collision():
    """Freshness AST dump cache evicts GC'd nodes and never returns a stale dump on reused object IDs."""
    import gc

    qc_visual._FRESHNESS_AST_DUMP_CACHE.clear()
    n1 = ast.parse("x = 1")
    k1 = (id(n1), False)
    assert qc_visual._freshness_ast_dump_cached(n1, include_attributes=False) == ast.dump(n1, include_attributes=False)
    assert k1 in qc_visual._FRESHNESS_AST_DUMP_CACHE
    del n1
    gc.collect(0)
    assert k1 not in qc_visual._FRESHNESS_AST_DUMP_CACHE
    n2, n3 = ast.parse("y = 2"), ast.parse("z = 3")
    qc_visual._FRESHNESS_AST_DUMP_CACHE[(id(n3), False)] = (qc_visual.weakref.ref(n2), "STALE_WRONG_DUMP")
    d3 = qc_visual._freshness_ast_dump_cached(n3, include_attributes=False)
    assert d3 == ast.dump(n3, include_attributes=False) and d3 != "STALE_WRONG_DUMP"


def test_delivery_readiness_wires_portrait_audit_cache_path(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    """Live delivery readiness forwards a disk cache_path into audit_portraits for warm-run reuse."""
    captured: list[dict] = []
    monkeypatch.setattr(
        qc_delivery,
        "audit_portraits",
        lambda **kw: (captured.append(dict(kw)), {"ok": True, "status": "PASS", "checked_count": 0, "violations": []})[
            1
        ],
    )
    ep_dir = tmp_path / "videos" / "demo-ep"
    ep_dir.mkdir(parents=True)
    qc_local.check_live_delivery_readiness(tmp_path, episode_dir=ep_dir)
    assert (
        len(captured) == 1
        and Path(captured[0]["cache_path"]) == tmp_path / "build" / "qc_portrait_audit_cache_demo-ep.json"
    )


def test_static_qc_lint_ignore_attribute_setattr_and_kwarg_bypass_guard(tmp_path: Path, write_files):
    """Static QC catches direct .lint_ignore/._lint_ignore attributes, setattr(), and lint_ignore=True kwargs."""
    shot_src = (
        "class S01Bypass:\n    def construct(self):\n"
        "        hero = hero_card()\n        hero.lint_ignore = True\n        hero._lint_ignore = True\n"
        "        setattr(hero, 'lint_ignore', True)\n        h2 = bank_card_3d(lint_ignore=True)\n"
        "        ln = Line(LEFT, RIGHT)\n        ln.lint_ignore = True\n        lbl = ar('نص')\n"
        "        ln.next_to(lbl, DOWN, buff=0.20)\n        ln2 = Line(LEFT, RIGHT, lint_ignore=True)\n"
        "        ln2.next_to(lbl, DOWN, buff=0.20)\n        ic = load_icon('shield', lint_ignore=True)\n"
        "        setattr(my_svg, 'lint_ignore', True)\n"
    )
    write_files({"videos/demo/chapters/shots01_bypass.py": shot_src})
    ch_dir = tmp_path / "videos" / "demo" / "chapters"
    joined_hero = "\n".join(qc_delivery._audit_hero_lint_ignore_bypasses(ch_dir, tmp_path)[0])
    assert all(
        tok in joined_hero
        for tok in (
            "hero.lint_ignore = True",
            "hero._lint_ignore = True",
            "setattr(hero, 'lint_ignore', True)",
            "bank_card_3d(..., lint_ignore=True)",
        )
    )
    conduit_vis = qc_visual._ConduitLintIgnoreVisitor("videos/demo/chapters/shots01_bypass.py")
    conduit_vis.visit(ast.parse(shot_src, filename=str(ch_dir / "shots01_bypass.py")))
    assert len(conduit_vis.violations) >= 2
    assert_audit_violations(
        qc_local.audit_static_scene_and_rtl_ast(episode_dir=tmp_path / "videos" / "demo", repo_root=tmp_path),
        "load_icon(..., lint_ignore=True)",
        "setattr(my_svg, 'lint_ignore', True)",
    )


def test_qc_declarative_rehook_parity_reveal_hooks_and_step_cue_audit(tmp_path: Path, write_files):
    """Positive & negative QC tests for declarative re-hooks, dead extra_cues, reveal-mode hooks, and step cues."""
    assert not hasattr(qc_local, "_LEGACY_END_OF_SHOT_DESERTS")
    checks, viols = qc_delivery._audit_aligned_retention_and_pacing(
        REPO_ROOT, REPO_ROOT / "videos" / "iraq-digital-govt"
    )
    assert checks > 0 and viols == [], viols
    drivers_src = (
        "CH01_WORD_CUES = [('S01:valid', 'كلمة اولى', 0.5), ('s01.rehook', 'كلمة ثانية', 4.0)]\n"
        "class Chapter01:\n    SHOTS = (S01Demo,)\n"
        "    RETENTION_BEATS = (('s01.rehook', 'audio only', 'rehook_pattern_interrupt'),)\n"
        "    CAMERA_FOCUS_PUSHES = {'S01Demo': focus(extra_cues=('S01:dead_cue',))}\n"
    )
    write_files(
        {
            "components/shot_helpers.py": (
                "def _reveal_show_body(): pass\ndef _reveal_cued_body(): complete_revealed_cue()\n"
                "def reveal_graph_body(): complete_revealed_cue()\n"
                "def _reveal_linear_body(): complete_revealed_cue()\n"
            ),
            "videos/demo/script_segments.json": json.dumps(
                {
                    "timeline_duration_s": 12.0,
                    "gap_s": 0.1,
                    "segments": [
                        {"chapter": 1, "kind": "narration", "ar": "كلمة اولى كلمة ثانية كلمة ثالثة كلمة رابعة"}
                    ],
                }
            ),
            "videos/demo/chapters/drivers.py": drivers_src,
            "videos/demo/chapters/shots01_demo.py": (
                "class S01Demo:\n    def construct(self):\n        play_rehook_beat(self, cue_key='s01.rehook')\n"
                "        self.wait_until('S01:missing_step')\n"
            ),
        }
    )
    syn_ep = tmp_path / "videos" / "demo"
    joined = "\n".join(qc_delivery._audit_aligned_retention_and_pacing(tmp_path, syn_ep)[1])
    assert all(
        tok in joined
        for tok in (
            "missing declarative visual config",
            "imperative re-hook call play_rehook_beat()",
            "extra_cue 'S01:dead_cue' not found",
            "_reveal_show_body missing complete_revealed_cue",
        )
    )
    cue_viols, _ = qc_delivery._audit_driver_cue_keys_orphans_and_micro_shots(
        syn_ep, ast.parse(drivers_src), "videos/demo", {}
    )
    assert any("unknown ch01 cue key 'S01:missing_step'" in v for v in cue_viols)


def test_qc_core_loudness_fallback_short_term_and_momentary_parity(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    """Fallback qc_core.loudness() returns short-term and momentary maxima and feeds export ceiling checks."""
    sample = tmp_path / "sample.mp4"
    sample.write_bytes(b"mp4")
    ebur_stderr = (
        "[Parsed_ebur128_0] t: 0.4   M: -5.2 S: -7.1  I: -14.0 LUFS\n"
        "[Parsed_ebur128_0] t: 4.5   M: -6.8 S: -9.4  I: -14.1 LUFS\n"
        "Summary:\n  Integrated loudness:\n    I: -14.1 LUFS\n  Loudness range:\n    LRA: 4.2 LU\n  True peak:\n"
        "    Peak: -1.5 dBFS\n"
    )
    monkeypatch.setattr(
        qc_core, "run_subprocess", lambda *_a, **_kw: SimpleNamespace(returncode=0, stdout="", stderr=ebur_stderr)
    )
    res = qc_core.loudness(sample)
    assert res["lufs"] == -14.1 and res["lra"] == 4.2 and res["true_peak"] == -1.5
    assert res["short_term_max_lufs"] == -7.1 and res["momentary_max_lufs"] == -5.2 and res["lra_applicable"] is True
    fmt = {"duration": "10.0", "bit_rate": "10000000", "size": "12500000", "format_name": "mov,mp4"}
    v = {
        "codec_name": "hevc",
        "pix_fmt": "yuv420p",
        "width": 1920,
        "height": 1080,
        "r_frame_rate": "60/1",
        "duration": "10.0",
        "color_space": "bt709",
        "color_primaries": "bt709",
        "color_transfer": "bt709",
        "color_range": "tv",
    }
    au = {"codec_name": "aac", "sample_rate": "48000", "channels": 2, "duration": "10.0"}
    issues, _rep = qc_core.evaluate_export_encoding(
        fmt, v, au, loudness_info=res, standard="youtube", check_bitrate=False
    )
    joined = "\n".join(msg for _lvl, msg in issues)
    assert "3s short-term loudness -7.1 LUFS > ceiling -8.5 LUFS" in joined
    assert "400ms momentary loudness -5.2 LUFS > ceiling -6.0 LUFS" in joined


def test_qc_local_dedup_wcag_alignment_and_precomputed_gate_cache(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, patch_attrs, write_files
):
    """Eliminate duplicate APCA/WCAG passes, duplicate cue alignment passes, and populate gate precomputed keys."""
    apca_calls, orig_apca = [0], qc_delivery._theme_tokens.validate_all_apca_pairs
    monkeypatch.setattr(
        qc_delivery._theme_tokens,
        "validate_all_apca_pairs",
        lambda *a, **kw: (apca_calls.__setitem__(0, apca_calls[0] + 1), orig_apca(*a, **kw))[1],
    )
    assert qc_local.check_wcag_30_compliance()["ok"] is True and apca_calls[0] == 1
    align_calls, orig_align = [0], qc_delivery._align_chapters_word_cues
    monkeypatch.setattr(
        qc_delivery,
        "_align_chapters_word_cues",
        lambda *a, **kw: (align_calls.__setitem__(0, align_calls[0] + 1), orig_align(*a, **kw))[1],
    )
    write_files(
        {
            "videos/demo/script_segments.json": json.dumps(
                {
                    "timeline_duration_s": 8.0,
                    "gap_s": 0.1,
                    "segments": [
                        {"chapter": 1, "kind": "narration", "ar": "كلمة اولى كلمة ثانية كلمة ثالثة كلمة رابعة"}
                    ],
                }
            ),
            "videos/demo/chapters/drivers.py": (
                "CH01_WORD_CUES = [('s01.a', 'كلمة اولى', 0.5), ('s01.b', 'كلمة رابعة', 6.0)]\nclass Chapter01:\n"
                "    SHOTS = (S01Demo,)\n"
            ),
            "videos/demo/chapters/shots01_demo.py": (
                "class S01Demo:\n    def construct(self):\n        self.wait(1.0)\n"
            ),
        }
    )
    assert (
        qc_local.check_retention_pacing(repo_root=tmp_path, episode_dir=tmp_path / "videos" / "demo")["ok"] is True
        and align_calls[0] == 1
    )
    w30_calls = [0]

    def _counting_w30(*_a, **_kw):
        w30_calls[0] += 1
        return {"ok": True, "wcag_2_2_pairs": 10, "apca_pairs": 10, "violations": [], "detail": "ok"}

    patch_attrs(
        qc_local,
        {
            "check_wcag_30_compliance": _counting_w30,
            "check_clips_and_covers": lambda **_kw: {
                "name": "clips_and_covers",
                "ok": True,
                "detail": "ok",
                "clips_audit": {"ok": True},
                "freshness_audit": {"ok": True},
            },
            "check_standards_readiness": lambda **_kw: {"ok": True, "violations": [], "wcag_3_0": _counting_w30()},
            "audit_episode_editorial_and_bidi_hygiene": lambda **_kw: {"ok": True, "violations": []},
            "check_channel_branding": lambda **_kw: {"name": "channel_branding", "ok": True, "violations": []},
            "check_episode_contract": lambda **_kw: {"name": "episode_contract", "ok": True, "detail": "ok"},
            "audit_static_scene_and_rtl_ast": lambda **_kw: {"ok": True, "sentinel": "ast", "violations": []},
            "audit_portraits": lambda **_kw: {"ok": True, "sentinel": "port", "violations": []},
            "check_episode_facts_caveats": lambda *_a, **_kw: {"ok": True, "sentinel": "facts", "violations": []},
            "check_camera_and_hud_contracts": lambda **_kw: {
                "name": "camera_and_hud_contracts",
                "ok": True,
                "detail": "ok",
            },
            "check_retention_pacing": lambda **_kw: {
                "name": "retention_pacing",
                "ok": True,
                "detail": "ok",
                "violations": [],
            },
            "check_core_and_smoke": lambda **_kw: {"name": "core_and_smoke", "ok": True, "detail": "ok"},
            "_audit_c2pa_and_ssimulacra2_gates": lambda *_a, **_kw: (
                {"ok": True, "policy": "forbid", "files_checked": 0, "flagged": []},
                {"skipped": True, "ok": True},
            ),
        },
    )
    rep = qc_local.evaluate_quality_gate(
        env={},
        episode_dir=tmp_path / "videos" / "demo",
        repo_root=tmp_path,
        run_fn=lambda *_a, **_kw: SimpleNamespace(returncode=0, stdout="10 passed in 0.1s\n", stderr=""),
    )
    assert (
        w30_calls[0] == 1 and rep["_static_ast"]["sentinel"] == "ast" and rep["_portraits_audit"]["sentinel"] == "port"
    )
    assert (
        rep["_episode_facts_audit"]["sentinel"] == "facts"
        and rep["_channel_branding"]["ok"] is True
        and rep["_retention_pacing"]["ok"] is True
    )


def test_qc_local_pruned_focus_deserts_and_headless_contrast_fail_closed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, write_files
):
    """Stale focus desert waivers & orphan exemption are pruned, and headless contrast audits fail closed on 0 checks.
    """
    assert not hasattr(qc_local, "_LEGACY_END_OF_SHOT_DESERTS")
    assert not hasattr(qc_local, "_CANONICAL_VISUAL_MODULES_BASELINE_TS")
    assert not hasattr(qc_local, "_LEGACY_ORPHAN_SCENE_CLASSES")
    write_files(
        {
            "videos/demo/script_segments.json": json.dumps(
                {
                    "timeline_duration_s": 50.0,
                    "gap_s": 0.1,
                    "segments": [
                        {
                            "chapter": 4,
                            "kind": "narration",
                            "ar": "كلمة اولى كلمة ثانية كلمة ثالثة كلمة رابعة كلمة خامسة كلمة سادسة",
                        }
                    ],
                }
            ),
            "videos/demo/chapters/drivers.py": (
                "CH04_WORD_CUES = [('s22.a', 'كلمة اولى', 1.0), ('s24.a', 'كلمة سادسة', 44.0)]\n"
                "class Chapter04:\n    SHOTS = (S22OutsideTax, S24SocialAds)\n"
                "    CAMERA_FOCUS_PUSHES = {'S22OutsideTax': focus(), 'S24SocialAds': focus()}\n"
            ),
        }
    )
    _, viols = qc_delivery._audit_aligned_retention_and_pacing(
        tmp_path, tmp_path / "videos" / "demo", strict_end_of_shot=False
    )
    assert any("aligned focus-push desert" in v and "ch04:S22OutsideTax -> ch04:S24SocialAds" in v for v in viols)
    empty_root = tmp_path / "empty_repo"
    empty_root.mkdir()
    orig_find = qc_local.importlib.util.find_spec
    monkeypatch.setattr(
        qc_local.importlib.util,
        "find_spec",
        lambda name, *a, **kw: None if name == "manim" else orig_find(name, *a, **kw),
    )
    track_res = qc_delivery._audit_ui_track_boundaries_and_overrides(repo_root=empty_root)
    assert track_res["ok"] is False and any("checked 0 files" in v for v in track_res["violations"])
    monkeypatch.setattr(qc_delivery._theme_tokens, "validate_all_wcag_pairs", lambda: [])
    monkeypatch.setattr(qc_delivery, "validate_apca_contrast_pairs", lambda: [])
    w30 = qc_local.check_wcag_30_compliance(repo_root=REPO_ROOT)
    assert w30["ok"] is False
    assert any("WCAG 2.2 contrast audit checked 0 token pairs" in v for v in w30["violations"])
    assert any("APCA contrast audit checked 0 token pairs" in v for v in w30["violations"])


def test_qc_local_png_srgb_fallback_and_dual_iccp_srgb_rejection(tmp_path: Path):
    """PNG metadata audit enforces sRGB fallback by default, rejects dual iCCP+sRGB, and passes brand cICP+sRGB
    round-trips.
    """
    import inspect, shutil, zlib

    assert inspect.signature(qc_visual._validate_png_color_chunks).parameters["require_srgb_fallback"].default is True
    assert inspect.signature(qc_local.audit_rendered_pngs).parameters["require_srgb_fallback"].default is True
    assert inspect.signature(qc_local.audit_clips_directory).parameters["check_srgb_fallback"].default is True

    def _chunk(ctype: bytes, data: bytes) -> bytes:
        return struct.pack(">I", len(data)) + ctype + data + struct.pack(">I", zlib.crc32(ctype + data) & 0xFFFFFFFF)

    def _make_png(w: int, h: int, color_type: int, *extra_chunks: tuple[bytes, bytes]) -> bytes:
        ihdr = struct.pack(">IIBBBBB", w, h, 8, color_type, 0, 0, 0)
        parts = [b"\x89PNG\r\n\x1a\n", _chunk(b"IHDR", ihdr)]
        parts.extend(_chunk(ct, pl) for ct, pl in extra_chunks)
        parts.extend([_chunk(b"IDAT", zlib.compress(b"\x00\x00\x00\x00")), _chunk(b"IEND", b"")])
        return b"".join(parts)

    cicp_chunk = (b"cICP", bytes(qc_visual.PNG_CICP_SRGB_PAYLOAD))
    srgb_chunk = (b"sRGB", b"\x00")
    iccp_chunk = (b"iCCP", b"sRGB\x00\x00" + zlib.compress(b"icc"))
    ep_valid, ep_no_srgb, ep_dual = (
        tmp_path / "videos" / "ep_valid",
        tmp_path / "videos" / "ep_no_srgb",
        tmp_path / "videos" / "ep_dual",
    )
    for d, chs in (
        (ep_valid, (cicp_chunk, srgb_chunk)),
        (ep_no_srgb, (cicp_chunk,)),
        (ep_dual, (cicp_chunk, iccp_chunk, srgb_chunk)),
    ):
        (d / "clips").mkdir(parents=True)
        (d / "clips" / "ch01_S01.png").write_bytes(_make_png(1280, 720, 2, *chs))
    assert qc_local.audit_clips_directory(ep_valid, repo_root=tmp_path, check_flat_background=False)["ok"] is True
    r_miss = qc_local.audit_clips_directory(ep_no_srgb, repo_root=tmp_path, check_flat_background=False)
    assert_audit_violations(r_miss, "missing or invalid PNG sRGB fallback chunk")
    r_dual = qc_local.audit_clips_directory(
        ep_dual, repo_root=tmp_path, check_flat_background=False, check_srgb_fallback=False
    )
    assert_audit_violations(r_dual, "both iCCP and sRGB chunks")
    bad_intent_errs = qc_visual._validate_png_color_chunks(
        "x.png",
        {
            "cicp": bytes(qc_visual.PNG_CICP_SRGB_PAYLOAD),
            "has_iccp": False,
            "has_srgb": True,
            "srgb_intent": 9,
            "dual_iccp_srgb": False,
        },
    )
    assert any("rendering intent 0..3" in e for e in bad_intent_errs)
    # Brand cICP + sRGB round-trip on a temp copy passes while dual iCCP+sRGB and bad intent fail
    bdir = tmp_path / "brand_copy"
    bdir.mkdir()
    for _svg, png_name, _w, _h, _alpha in brand_assets.BRAND_PNG_SPECS:
        shutil.copy2(REPO_ROOT / "assets" / "brand" / png_name, bdir / png_name)
    brand_assets._brand_inject_png_cicp(bdir / "logo_avatar_1080.png")
    assert brand_assets.brand_audit_png_masters_and_downscale(bdir)["ok"] is True
    (bdir / "logo_nobg.png").write_bytes(_make_png(1080, 1080, 6, cicp_chunk, iccp_chunk, srgb_chunk))
    assert_audit_violations(brand_assets.brand_audit_png_masters_and_downscale(bdir), "both iCCP and sRGB chunks")
    (bdir / "logo_nobg.png").write_bytes(_make_png(1080, 1080, 6, cicp_chunk, (b"sRGB", b"\x09")))
    assert_audit_violations(brand_assets.brand_audit_png_masters_and_downscale(bdir), "rendering intent")


def _synth_audio_qc_stderr(left_samples, right_samples) -> str:
    """Compute real 48 kHz stereo phase correlation, DC offset, peak dBFS, and flat factor as FFmpeg stderr."""
    import math

    n = len(left_samples)
    dc_l, dc_r = sum(left_samples) / n, sum(right_samples) / n
    dc_overall = 0.5 * (dc_l + dc_r)
    num = sum(a * b for a, b in zip(left_samples, right_samples))
    den = math.sqrt(sum(a * a for a in left_samples) * sum(b * b for b in right_samples))
    phase = (num / den) if den > 1e-12 else 1.0
    peak_lin = max(max(abs(x) for x in left_samples), max(abs(x) for x in right_samples))
    peak_db = 20.0 * math.log10(peak_lin) if peak_lin > 0.0 else float("-inf")
    flat_runs = sum(
        1
        for ch in (left_samples, right_samples)
        for i in range(1, n)
        if abs(ch[i]) >= peak_lin - 1e-6 and abs(ch[i - 1]) >= peak_lin - 1e-6
    )
    flat_factor = float(flat_runs) / 100.0 if peak_lin >= 0.999 else 0.0
    return (
        f"[ametadata] lavfi.aphasemeter.phase={phase:.6f}\n"
        f"[ametadata] lavfi.aphasemeter.phase={phase:.6f}\n"
        "[astats] Overall\n"
        f"[astats] DC offset: {dc_overall:.6f}\n"
        f"[astats] Peak level dB: {peak_db:.6f}\n"
        f"[astats] Flat factor: {flat_factor:.6f}\n"
        "Summary:\n  Integrated loudness:\n    I:         -14.0 LUFS\n  Loudness range:\n    LRA:         3.0 LU\n"
        f"  True peak:\n    Peak:       {min(peak_db, -1.5) if peak_lin < 0.999 else 0.0:.2f} dBFS\n"
    )


def test_single_pass_audio_phase_dc_clipping_measure_loudness(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    """Single-pass measure_loudness detects clean in-phase, inverted phase, +0.15 DC bias, and flat-top clipping."""
    import math

    wav = tmp_path / "syn.wav"
    wav.write_bytes(b"RIFF")
    n = 48000
    sine = [0.25 * math.sin(2.0 * math.pi * 440.0 * i / 48000.0) for i in range(n)]
    cases = {
        "clean": (sine, sine),
        "inverted": (sine, [-x for x in sine]),
        "dc_bias": ([x + 0.15 for x in sine], [x + 0.15 for x in sine]),
        "clipped": ([max(-1.0, min(1.0, 8.0 * x)) for x in sine], [max(-1.0, min(1.0, 8.0 * x)) for x in sine]),
    }
    calls = 0
    for name, (l_ch, r_ch) in cases.items():
        stderr = _synth_audio_qc_stderr(l_ch, r_ch)

        def _fake_run(cmd, **_kw):
            nonlocal calls
            calls += 1
            assert "aphasemeter=video=0" in " ".join(cmd) and "astats=metadata=1:reset=0" in " ".join(cmd)
            return subprocess.CompletedProcess(cmd, 0, stdout="", stderr=stderr)

        monkeypatch.setattr(qc_core, "run_subprocess", _fake_run)
        rep = qc_core.measure_loudness(wav)
        assert rep["parsed"] is True and rep["phase_correlation_mean"] is not None
        if name == "clean":
            assert rep["within_phase"] is True and rep["within_dc_offset"] is True and rep["within_clipping"] is True
        elif name == "inverted":
            assert rep["phase_correlation_mean"] < 0.0 and rep["within_phase"] is False
        elif name == "dc_bias":
            assert abs(rep["dc_offset"]) > 0.10 and rep["within_dc_offset"] is False
        elif name == "clipped":
            assert rep["flat_factor"] >= 3.0 and rep["within_clipping"] is False
    assert calls == 4


def test_audio_signal_integrity_export_and_dubbing_stems_gates(tmp_path: Path):
    """Export QC and audit_dubbing_stems enforce phase/DC/clipping gates, warn <0.25, and keep legacy compat."""
    from pipeline import localization_and_publish as lp

    probe_stereo = {
        "format": {"duration": "10.0", "bit_rate": "10000000"},
        "streams": [
            {
                "codec_type": "video",
                "codec_name": "h264",
                "codec_tag_string": "avc1",
                "width": 1920,
                "height": 1080,
                "sample_aspect_ratio": "1:1",
                "display_aspect_ratio": "16:9",
                "chroma_location": "left",
                "r_frame_rate": "60/1",
                "avg_frame_rate": "60/1",
                "pix_fmt": "yuv420p",
                "profile": "High",
                "level": 42,
                "field_order": "progressive",
                "color_space": "bt709",
                "color_primaries": "bt709",
                "color_transfer": "bt709",
                "color_range": "tv",
                "duration": "10.0",
                "bit_rate": "9700000",
            },
            {
                "codec_type": "audio",
                "codec_name": "aac",
                "profile": "LC",
                "sample_rate": "48000",
                "channels": 2,
                "bit_rate": "256000",
                "duration": "10.0",
            },
        ],
    }
    base_loud = {
        "lufs": -14.0,
        "true_peak": -1.5,
        "lra": 5.0,
        "short_term_max_lufs": -11.0,
        "momentary_max_lufs": -9.0,
        "lra_applicable": True,
    }
    # Legacy payload without new keys remains passing
    assert (
        qc_local.evaluate_export_media(probe_stereo, loudness_info=base_loud, profile="facebook-1080p60")["ok"] is True
    )
    # Phase warning between 0.0 and 0.25 is non-blocking
    warn_rep = qc_local.evaluate_export_media(
        probe_stereo,
        loudness_info={
            **base_loud,
            "phase_correlation_mean": 0.12,
            "dc_offset": 0.0,
            "flat_factor": 0.0,
            "peak_level_db": -1.5,
        },
        profile="facebook-1080p60",
    )
    assert warn_rep["ok"] is True and any("phase correlation" in w for w in warn_rep["warnings"])
    # Hard failures emit violations + fix hints
    bad_rep = qc_local.evaluate_export_media(
        probe_stereo,
        loudness_info={
            **base_loud,
            "phase_correlation_mean": -0.5,
            "dc_offset": 0.15,
            "flat_factor": 12.0,
            "peak_level_db": 0.0,
        },
        profile="facebook-1080p60",
    )
    assert_audit_violations(bad_rep, ("audio_phase_correlation", "audio_dc_offset", "audio_clipping"))
    for prefix in ("audio_phase_correlation", "audio_dc_offset", "audio_clipping"):
        assert "Re-encode master" not in lp._fix_hint_for_export_violation(f"{prefix}: bad", "facebook-1080p60")
    # Mono stream safely skips phase check
    probe_mono = {
        **probe_stereo,
        "streams": [probe_stereo["streams"][0], {**probe_stereo["streams"][1], "channels": 1}],
    }
    mono_rep = qc_local.evaluate_export_media(
        probe_mono, loudness_info={**base_loud, "phase_correlation_mean": -0.9}, profile="facebook-1080p60"
    )
    assert "audio_phase_correlation" not in mono_rep["checks"]
    # Dubbing stems audit fails closed on inverted phase / DC / clipping
    stems_dir = tmp_path / "stems"
    stems_dir.mkdir()
    for name in qc_core.REQUIRED_DUBBING_STEMS:
        (stems_dir / name).write_bytes(b"RIFF")
    _probe = lambda _p: ({}, {}, {"codec_name": "pcm_s24le", "sample_rate": "48000", "channels": 2})
    _meas = lambda p: {
        "lufs": -14.0 if "dialogue" in p.name else -36.0,
        "true_peak": -1.5,
        "phase_correlation_mean": -0.4 if "dialogue" in p.name else 0.9,
        "dc_offset": 0.05 if "me_stem" in p.name else 0.0,
        "flat_factor": 8.0 if "sfx_bus" in p.name else 0.0,
        "peak_level_db": 0.0 if "sfx_bus" in p.name else -2.0,
    }
    stem_rep = qc_core.audit_dubbing_stems(stems_dir, probe_fn=_probe, loudness_fn=_meas)
    assert_audit_violations(
        stem_rep,
        ("dialogue_ar_iq.wav: stereo phase", "me_stem_48khz.wav: |DC offset|", "sfx_bus_48khz.wav: flat_factor"),
    )


def test_qc_local_clip_ocr_cli_annassign_hero_bypass_and_delivery_wiring(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, write_files
):
    """Verify --check-clip-ocr CLI/delivery wiring, AnnAssign hero lint_ignore guard, and branding/pacing delivery
    checks.
    """
    monkeypatch.setattr(qc_local.shutil, "which", lambda name: "/usr/bin/tesseract" if name == "tesseract" else None)
    assert qc_local.parse_args(["--audit-deliver"]).check_clip_ocr is True
    assert qc_local.parse_args(["--audit-deliver", "--no-check-clip-ocr"]).check_clip_ocr is False
    assert qc_local.parse_args(["--audit-deliver", "--check-clip-ocr"]).check_clip_ocr is True
    monkeypatch.setattr(qc_local.shutil, "which", lambda _name: None)
    assert qc_local.parse_args(["--audit-deliver"]).check_clip_ocr is True
    assert qc_local.parse_args(["--audit-deliver"]).require_hydrated is True
    assert qc_local.parse_args(["--audit-deliver", "--no-require-hydrated"]).require_hydrated is False
    assert qc_local.parse_args(["--audit-deliver", "--check-clip-ocr"]).check_clip_ocr is True
    write_files(
        {
            "videos/demo/chapters/shots01_ann.py": (
                "class S01Ann:\n    def construct(self):\n        hero: VGroup = hero_card()\n"
                "        hero.lint_ignore = True\n"
            )
        }
    )
    hero_viols, _ = qc_delivery._audit_hero_lint_ignore_bypasses(tmp_path / "videos" / "demo" / "chapters", tmp_path)
    assert any("hero.lint_ignore = True" in v for v in hero_viols)
    captured_ocr: list[bool] = []
    monkeypatch.setattr(
        qc_delivery,
        "audit_clips_directory",
        lambda **kw: (
            captured_ocr.append(bool(kw.get("check_clip_ocr"))),
            {
                "ok": True,
                "checked_count": 0,
                "non_hd_files": [],
                "violations": [],
                "visual_qc": {"ok": True, "violations": []},
            },
        )[1],
    )
    ep = tmp_path / "videos" / "demo"
    sentinel_brand = {"name": "channel_branding", "ok": True, "violations": [], "sentinel": "brand"}
    sentinel_pace = {"name": "retention_pacing", "ok": True, "violations": [], "sentinel": "pace"}
    res = qc_local.check_live_delivery_readiness(
        root_dir=tmp_path,
        episode_dir=ep,
        options=qc_local.DeliveryReadinessOptions(check_clip_ocr=True),
        cache=qc_local.DeliveryReadinessCache(
            freshness_audit={"ok": True, "violations": []},
            standards_readiness={"ok": True, "violations": []},
            editorial_bidi_hygiene={"ok": True, "violations": []},
            static_ast={"ok": True, "violations": []},
            portraits_audit={"ok": True, "violations": []},
            episode_facts_audit={"ok": True, "violations": []},
            camera_hud_contracts={"ok": True, "violations": []},
            main_title_scale_band={"ok": True, "violations": []},
            media_manifest={"ok": True, "violations": []},
            channel_branding=sentinel_brand,
            retention_pacing=sentinel_pace,
        ),
    )
    assert captured_ocr == [True]
    assert res["checks"]["channel_branding"].get("sentinel") == "brand"
    assert res["checks"]["retention_pacing"].get("sentinel") == "pace"


def test_zero_waiver_3d_hud_and_blanket_chapter_lint_bypass_ban(tmp_path: Path, write_files, repo_ast_cache):
    """Verify dead 3D HUD waiver is deleted and chapter lint_ignore bypasses are banned except flow_conduit."""
    assert not hasattr(qc_local, "_LEGACY_NEW_3D_HUD_LOCK_BASELINE")
    assert "_LEGACY_NEW_3D_HUD_LOCK_BASELINE" not in repo_ast_cache.get_text(REPO_ROOT / "pipeline" / "qc_local.py")

    cam_res = qc_local.check_camera_and_hud_contracts(repo_root=REPO_ROOT)
    assert cam_res["ok"] is True and cam_res["violations"] == []

    write_files(
        {
            "videos/demo/chapters/shots01_bypasses.py": (
                "class S01Demo:\n"
                "    def construct(self):\n"
                "        sc = balance_scale(lint_ignore=True)\n"
                "        for m in items:\n"
                "            mark_lint_ignore(m)\n"
                "        x = custom_widget()\n"
                "        x.lint_ignore = True\n"
                "        setattr(x, 'lint_ignore', True)\n"
                "        track = flow_conduit(LEFT, RIGHT, lint_ignore=True)\n"
                "        mark_lint_ignore(track)\n"
            ),
        }
    )
    viols, _ = qc_delivery._audit_hero_lint_ignore_bypasses(tmp_path / "videos" / "demo" / "chapters", tmp_path)
    joined = "\n".join(viols)
    assert "balance_scale(..., lint_ignore=True)" in joined
    assert "mark_lint_ignore(m)" in joined
    assert "x.lint_ignore = True" in joined
    assert "setattr(x, 'lint_ignore', True)" in joined
    assert "flow_conduit" not in joined and "track" not in joined


# ---------------------------------------------------------------------------
# Local QC/Security-Only Fixtures & Helpers
# ---------------------------------------------------------------------------


@pytest.fixture
def clean_synthetic_portrait(pil_image, pil_draw):
    """Return a clean 256x384 (2:3) synthetic portrait with sharp face-ROI and natural torso texture."""
    im = pil_image.new("RGB", (256, 384), (70, 75, 85))
    draw = pil_draw.Draw(im)
    for x in range(0, 256, 8):
        shade = 60 + (x * 19) % 45
        draw.line([(x, 0), (x + 12, 60)], fill=(shade, shade + 4, shade + 8), width=3)
    draw.ellipse((74, 58, 182, 198), fill=(190, 150, 130), outline=(40, 30, 25), width=3)
    draw.ellipse((96, 102, 118, 118), fill=(25, 25, 25))
    draw.ellipse((138, 102, 160, 118), fill=(25, 25, 25))
    draw.line([(104, 158), (152, 158)], fill=(60, 30, 30), width=4)
    for y in range(66, 190, 10):
        draw.line([(84, y), (172, y + 3)], fill=(120 + (y % 50), 90, 80), width=2)
    for y in range(240, 384, 6):
        for x in range(0, 256, 10):
            c = 35 + ((x + y * 3) % 30)
            draw.rectangle((x, y, x + 5, y + 3), fill=(c, c + 3, c + 8))
    return im


@pytest.fixture
def audit_single_portrait(tmp_path):
    """Return a helper that writes a single portrait under an isolated repo root and runs qc_local.audit_portraits."""

    def _run(name: str, im, metadata: dict | None = None, **kwargs) -> dict:
        root = tmp_path / name
        ep_cfg = root / "videos" / qc_local.DEFAULT_EPISODE_SLUG / "episode_config.py"
        ep_cfg.parent.mkdir(parents=True, exist_ok=True)
        ep_cfg.write_text(f'PORTRAIT_REGISTRY = {{"s": "{name}.png"}}\n', encoding="utf-8")
        p = root / "assets" / "people" / f"{name}.png"
        p.parent.mkdir(parents=True, exist_ok=True)
        im.save(p, "PNG")
        if metadata is None:
            metadata = {
                "portraits": {
                    f"{name}.png": {
                        "sha256": hashlib.sha256(p.read_bytes()).hexdigest(),
                        "capture_type": "formal_headshot",
                        "pose": "composed_non_speaking",
                        "source_url": f"https://upload.wikimedia.org/wikipedia/commons/a/a1/{name}.png",
                    }
                }
            }
        (root / "assets" / "people" / "portraits_metadata.json").write_text(json.dumps(metadata), encoding="utf-8")
        return qc_local.audit_portraits(repo_root=root, **kwargs)

    return _run


class FakeRGBImage:
    """Minimal RGB image double supporting resize/crop/convert/getextrema/tobytes without Pillow."""

    def __init__(self, rgb: tuple[int, int, int] = (20, 20, 20), size: tuple[int, int] = (128, 72), mode: str = "RGB"):
        self.mode = mode
        self.size = size
        self.width, self.height = size
        self._rgb = rgb

    def resize(self, size, *_a, **_kw):
        return FakeRGBImage(self._rgb, size=size, mode=self.mode)

    def crop(self, *_a, **_kw):
        return self

    def convert(self, mode="RGB", *_a, **_kw):
        return FakeRGBImage(self._rgb, size=self.size, mode=mode)

    def getextrema(self):
        if self.mode == "L":
            return (self._rgb[0], self._rgb[0])
        return tuple((c, c) for c in self._rgb)

    def tobytes(self):
        if self.mode == "L":
            return bytes([self._rgb[0]]) * (self.width * self.height)
        return bytes(self._rgb) * (self.width * self.height)


class FakeBombImage:
    """Minimal decompression-bomb image double for 64MP guard tests."""

    def __init__(self, size: tuple[int, int] = (9000, 9000)):
        self.size = size

    def close(self):
        pass

    def load(self):
        raise AssertionError("load() must not be called on >64MP decompression bomb")

    def convert(self, *_a, **_kw):
        raise AssertionError("convert() must not be called on >64MP decompression bomb")


@pytest.fixture(scope="session")
def live_wcag_contrast_audit():
    """Session-scoped live-repo WCAG 2.2 + APCA contrast audit."""
    return qc_local.check_wcag_contrast()


@pytest.fixture(scope="session")
def live_wcag_30_audit():
    """Session-scoped live-repo WCAG 3.0 APCA compliance audit."""
    return qc_local.check_wcag_30_compliance()


@pytest.fixture(scope="session")
def live_channel_branding_audit():
    """Session-scoped live-repo channel branding QC audit."""
    return qc_local.check_channel_branding(repo_root=REPO_ROOT)


@pytest.fixture(scope="session")
def live_portraits_audit():
    """Session-scoped live-repo portraits provenance & visual quality audit."""
    return qc_local.audit_portraits(repo_root=REPO_ROOT)


@pytest.fixture(scope="session")
def live_delivery_audit(
    live_clips_audit, live_editorial_bidi_audit, live_static_ast_audit, live_portraits_audit, live_episode_facts_audit
):
    """Session-scoped live-repo delivery readiness audit reusing precomputed session audits."""
    return qc_local.check_live_delivery_readiness(
        root_dir=REPO_ROOT,
        cache=qc_local.DeliveryReadinessCache(
            clips_audit=live_clips_audit,
            editorial_bidi_hygiene=live_editorial_bidi_audit,
            static_ast=live_static_ast_audit,
            portraits_audit=live_portraits_audit,
            episode_facts_audit=live_episode_facts_audit,
        ),
    )


def assert_audit_violations(report: dict, *expected_tokens, ok: bool = False, case_sensitive: bool = False):
    """Assert an audit report's `ok` flag and that each expected token appears in `violations`."""
    assert report["ok"] is ok, f"Expected ok={ok}, got {report}"
    violations = report.get("violations", [])
    tokens = (
        expected_tokens[0] if len(expected_tokens) == 1 and not isinstance(expected_tokens[0], str) else expected_tokens
    )
    for tok in tokens:
        if case_sensitive:
            assert any(tok in v for v in violations), f"Missing {tok!r} in {violations}"
        else:
            assert any(tok.lower() in v.lower() for v in violations), f"Missing {tok!r} in {violations}"


def test_expanded_denylists_and_google_cloud_allowlist():
    """Verify hardware/signage/landmark denylists block off-subject tokens while preserving Google Cloud allowlist."""
    assert qc_local.MIN_MANIFEST_NATIVE_8K_RATIO > 0.50
    for token in (
        "TP-LINK",
        "ZyXEL",
        "ViewSonic",
        "POLAND25.EU",
        "Powerhouse",
        "San Camilo",
        "Hermitage",
        "Royal Armoury",
        "Abu Dhabi",
    ):
        assert media_selector.OCR_FORBIDDEN_RE.search(token), f"OCR_FORBIDDEN_RE missed {token!r}"
        assert (
            any(p in token.lower() for p in media_selector._FOREIGN_KIOSK_AND_OFF_SUBJECT_PATTERNS)
            or token.lower() in media_selector.CORPORATE_BRAND_TOKENS
            or any(k in token.lower() for k in media_selector.FORBIDDEN_KEYWORDS)
        ), f"Denylist missed {token!r}"
    assert "google cloud" in media_selector.APPROVED_ENGLISH_PHRASES
    assert media_selector.scan_ocr_foreign_text("Google Cloud 2026 WooCommerce Shopify PayPal") == []
    assert any("ocr_watermark" in f for f in media_selector.scan_ocr_foreign_text("TP-LINK router POLAND25.EU"))
    assert any("ocr_foreign_cyrillic" in f for f in media_selector.scan_ocr_foreign_text("Максимилиан центр"))


def test_clip_ocr_auto_mode_and_unhydrated_manifest_warning(tmp_path: Path, monkeypatch, make_png_bytes):
    """Auto clip OCR warns when tesseract is absent, fails closed when strict, and manifest audit warns on missing local
    plates.
    """
    clip = tmp_path / "ch01_S01Hook.png"
    clip.write_bytes(make_png_bytes(1280, 720))
    monkeypatch.setattr(shutil, "which", lambda _name: None)
    v_auto, w_auto = [], []
    qc_visual._audit_clips_ocr_screening([clip], v_auto, w_auto, strict_ocr=False)
    assert v_auto == [] and any("tesseract" in w.lower() for w in w_auto)
    v_strict, w_strict = [], []
    qc_visual._audit_clips_ocr_screening([clip], v_strict, w_strict, strict_ocr=True)
    assert any("ocr_unavailable" in v.lower() or "tesseract" in v.lower() for v in v_strict)
    mpath = tmp_path / "m.json"
    mpath.write_text(
        json.dumps(
            [make_manifest_entry(path="ch01_01/missing.jpg", source_width=7680, source_height=4320, is_8k=True)]
        ),
        encoding="utf-8",
    )
    res = media_selector.audit_media_manifest_native_resolution(
        manifest_path=mpath, repo_root=tmp_path, require_hydrated=False
    )
    assert any("missing under assets/real" in w.lower() for w in res.get("warnings", []))


@pytest.mark.requires_pil
@pytest.mark.requires_numpy
def test_bright_wash_and_portrait_masked_bg_face_screening():
    """Verify deterministic text-zone bright-wash detection and portrait-masked vs unmasked background face screening.
    """
    import numpy as np

    bright = np.full((360, 640, 3), 235, dtype=np.uint8)
    b_flags, _, _ = media_selector._detect_bright_wash_and_bg_faces(
        bright, check_bright_wash=True, check_bg_faces=False
    )
    assert any(f.startswith("bright_wash_text_zone:") for f in b_flags)
    skin_scene = np.full((360, 640, 3), 20, dtype=np.uint8)
    skin_scene[80:220, 420:540] = (195, 138, 108)
    f_unmasked, _, _ = media_selector._detect_bright_wash_and_bg_faces(skin_scene, check_bg_faces=True)
    assert any(f.startswith("unmasked_bg_face:") for f in f_unmasked)
    f_masked, _, _ = media_selector._detect_bright_wash_and_bg_faces(
        skin_scene, portrait_boxes=((0.62, 0.18, 0.90, 0.68),), check_bg_faces=True
    )
    assert f_masked == []


@pytest.mark.requires_pil
def test_check_clip_freshness_disk_cache_hit_invalidation_and_parallel_misses(tmp_path: Path, monkeypatch):
    """Standalone check_clip_freshness reuses build/qc_clip_visual_cache.json, invalidates on edit, and scans misses."""
    from PIL import Image as pil_image

    ep_dir = tmp_path / "videos" / "demo"
    clips_dir, ch_dir, brand_dir = ep_dir / "clips", ep_dir / "chapters", tmp_path / "assets" / "brand"
    for d in (clips_dir, ch_dir, brand_dir):
        d.mkdir(parents=True)
    logo_ref = brand_dir / "logo_nobg.png"
    pil_image.new("RGBA", (64, 64), (240, 180, 41, 255)).save(logo_ref)
    os.utime(logo_ref, (1000, 1000))
    ch_py = ch_dir / "shots01_demo.py"
    ch_py.write_text("class S01Demo:\n    pass\n", encoding="utf-8")
    os.utime(ch_py, (1000, 1000))
    for i in range(3):
        p = clips_dir / f"ch01_S0{i + 1}Demo.png"
        pil_image.new("RGB", (128, 72), (18, 28, 38)).save(p)
        os.utime(p, (2000, 2000))
    eval_calls: list[str] = []

    def _fake_pal(im, **_kw):
        eval_calls.append("hit")
        return {"ok": True, "reasons": []}

    monkeypatch.setattr(qc_visual, "_evaluate_top_left_logo_palette", _fake_pal)
    monkeypatch.setattr(qc_visual, "_load_reference_logo_palette", lambda _p: {"gold": (240, 180, 41)})
    r1 = qc_local.check_clip_freshness(ep_dir, repo_root=tmp_path)
    assert r1["ok"] is True and len(eval_calls) == 3 and (tmp_path / "build" / "qc_clip_visual_cache.json").is_file()
    r2 = qc_local.check_clip_freshness(ep_dir, repo_root=tmp_path)
    assert r2["ok"] is True and len(eval_calls) == 3
    p0 = clips_dir / "ch01_S01Demo.png"
    pil_image.new("RGB", (128, 72), (24, 34, 44)).save(p0)
    os.utime(p0, (2500, 2500))
    r3 = qc_local.check_clip_freshness(ep_dir, repo_root=tmp_path)
    assert r3["ok"] is True and len(eval_calls) == 4
    monkeypatch.setattr(qc_visual, "_load_reference_logo_palette", lambda _p: {"gold": (200, 140, 20)})
    r4 = qc_local.check_clip_freshness(ep_dir, repo_root=tmp_path)
    assert r4["ok"] is True and len(eval_calls) == 7


def test_static_ast_cache_value_key_deepcopy_and_unified_visitor_parity(tmp_path: Path):
    """Equal deepcopy editorial_rules hits _STATIC_AST_FILE_CACHE and unified visitor catches icons + omitted mobjects.
    """
    import copy

    ch_dir = tmp_path / "videos" / "demo" / "chapters"
    ch_dir.mkdir(parents=True)
    ch_py = ch_dir / "shots01_demo.py"
    ch_py.write_text(
        "class S01Demo(ShotScene):\n"
        "    def construct(self):\n"
        "        orphan_badge = badge('x')\n"
        "        ring = Circle()\n"
        "        ic = load_icon('home')\n"
        "        grp = VGroup(ring, ic)\n"
        "        self.play(FadeIn(grp))\n",
        encoding="utf-8",
    )
    rules1 = {"forbidden_terms": [{"pattern": "badword", "label": "bad", "replacement": "good"}]}
    rules2 = copy.deepcopy(rules1)
    qc_visual._STATIC_AST_FILE_CACHE.clear()
    b1 = {"rtl": [], "bidi": [], "layout": [], "scene": []}
    qc_visual._audit_single_static_ast_file(ch_py, tmp_path, ch_dir.resolve(), set(), rules1, b1)
    size_after_first = len(qc_visual._STATIC_AST_FILE_CACHE)
    b2 = {"rtl": [], "bidi": [], "layout": [], "scene": []}
    qc_visual._audit_single_static_ast_file(ch_py, tmp_path, ch_dir.resolve(), set(), rules2, b2)
    assert len(qc_visual._STATIC_AST_FILE_CACHE) == size_after_first == 1
    assert b1 == b2
    assert any("omitted from cine()/self.play()/self.add()" in v for v in b1["layout"])
    assert any("wrapped inside Circle(...)" in v for v in b1["layout"])


def test_freshness_shared_chapter_index_and_content_dump_memoization(tmp_path: Path, monkeypatch):
    """Freshness chapter index is shared across class/helper checks and skips ast.dump on unchanged segments."""
    ch_py = tmp_path / "shots01_demo.py"
    src = (
        "from _helpers import h1\ndef local_fn(): return h1()\nclass S01Demo:\n"
        "    def construct(self): return local_fn()\n"
    )
    ch_py.write_text(src, encoding="utf-8")
    cache: dict = {}
    idx1 = qc_visual._freshness_load_chapter_refs("shots01_demo.py", ch_py, cache)
    idx2 = qc_visual._freshness_load_chapter_refs("shots01_demo.py", ch_py, cache)
    assert idx1 is idx2 and idx1 is not None and "S01Demo" in idx1["class_names"] and "local_fn" in idx1["func_nodes"]
    h_src = "def f_same(): return 1\ndef f_diff(): return 2\n"
    h_hist = "def f_same(): return 1\ndef f_diff(): return 3\n"
    cur_h = qc_local._freshness_index_helper_module(ast.parse(h_src), src_text=h_src, lazy=True)
    hist_h = qc_local._freshness_index_helper_module(ast.parse(h_hist), src_text=h_hist, lazy=True)
    dump_calls: list[str] = []
    real_dump = ast.dump
    monkeypatch.setattr(ast, "dump", lambda n, **kw: dump_calls.append(type(n).__name__) or real_dump(n, **kw))
    qc_visual._FRESHNESS_CONTENT_DUMP_CACHE.clear()
    assert qc_visual._freshness_helper_symbol_changed("f_same", cur_h, hist_h) is False
    assert dump_calls == []
    assert qc_visual._freshness_helper_symbol_changed("f_diff", cur_h, hist_h) is True
    assert len(dump_calls) == 2


def test_qc_retention_shot_boundary_overrun_and_live_beats_reachability_audits(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, write_files
):
    """QC passes on iraq-digital-govt and flags injected shot-boundary overruns and live_beats-blocked extra_cues."""
    checks, viols = qc_delivery._audit_aligned_retention_and_pacing(
        REPO_ROOT, REPO_ROOT / "videos" / "iraq-digital-govt"
    )
    assert checks > 0 and viols == [], viols
    buggy_sh = (
        "def _cine_engine(live_beats=None):\n"
        "    if live_beats is not None:\n"
        "        run_live_beats()\n"
        "    else:\n"
        "        _run_budgeted_micro_beats()\n"
        "def _reveal_show_body(): complete_revealed_cue()\n"
        "def _reveal_cued_body(): complete_revealed_cue()\n"
        "def reveal_graph_body(): complete_revealed_cue()\n"
        "def _reveal_linear_body(): complete_revealed_cue()\n"
        "def _derive_live_beats_budget(scene): return is_overlay_cue_key(scene, 'k')\n"
    )
    drivers_src = (
        "CH01_WORD_CUES = [('s01.a', 'كلمة اولى', 0.5), ('s01.beat2', 'كلمة ثانية', 2.0), ('s02.start', 'كلمة ثالثة', "
        "4.0), ('s03.end', 'كلمة رابعة', 6.5)]\n"
        "class Chapter01:\n    SHOTS = (S01Demo, S02Next)\n"
        "    RETENTION_BEATS = (('s02.start', 'rehook s02', 'rehook_pattern_interrupt', {'text': 'عنوان'}),)\n"
        "    CAMERA_FOCUS_PUSHES = {'S01Demo': focus(extra_cues=('s01.beat2',))}\n"
    )
    write_files(
        {
            "components/shot_helpers.py": buggy_sh,
            "videos/demo/script_segments.json": json.dumps(
                {
                    "timeline_duration_s": 8.0,
                    "gap_s": 0.1,
                    "segments": [
                        {"chapter": 1, "kind": "narration", "ar": "كلمة اولى كلمة ثانية كلمة ثالثة كلمة رابعة"}
                    ],
                }
            ),
            "videos/demo/chapters/drivers.py": drivers_src,
            "videos/demo/chapters/shots01_demo.py": (
                "class S01Demo:\n    def construct(self):\n        show(self, 'S01', live_beats=lambda: [])\n"
                "class S02Next:\n    def construct(self): pass\n"
            ),
        }
    )

    def _buggy_next_bound(scene, consumed_keys, *, shot_prefixes=(), shot_id=None, hard_end=None):
        pending = getattr(scene, "_pending_visual_rehooks", None) or ()
        pending_keys = {s.get("cue_key") for s in pending if isinstance(s, dict)}
        ct = getattr(scene, "cue_times", None) or {}
        now = float(getattr(scene, "now", 0.0))
        vals = [
            float(v)
            for k, v in ct.items()
            if k not in consumed_keys and k not in pending_keys and float(v) >= now - 1e-4
        ]
        return min(vals) if vals else None

    monkeypatch.setattr(qc_delivery, "next_shot_boundary", _buggy_next_bound)
    joined = "\n".join(qc_delivery._audit_aligned_retention_and_pacing(tmp_path, tmp_path / "videos" / "demo")[1])
    assert "retention beat causes next_shot_boundary overrun" in joined
    assert "places _run_budgeted_micro_beats in live_beats else-branch" in joined
    assert "extra_cue 's01.beat2' is unreachable because live_beats blocks _run_budgeted_micro_beats" in joined
    assert "_reveal_show_body does not sync consumed cues" in joined
    assert "_derive_live_beats_budget excludes overlay cues" in joined


def test_mobile_layout_ast_guards_heading_bar_pitch_and_portrait_subtitle(tmp_path: Path, write_files):
    """Static AST audit rejects max_lines>=2 headings, 3D bar-label pitch overflow, and oversized portrait subtitles."""
    bad_ch = (
        "class S01Bad(ShotScene):\n"
        "    def construct(self):\n"
        "        d = fit_arabic_text('15 تشرين الأول', max_width=2.5, size=30, max_lines=2)\n"
        "        t1 = tower_3d(height=0.3, width=0.68, depth=0.38)\n"
        "        t2 = tower_3d(height=0.4, width=0.68, depth=0.38)\n"
        "        towers = VGroup(t1, t2).arrange(RIGHT, buff=0.78)\n"
        "        l1 = scaled_ar_label('84 مليون', max_width=1.65, size=24).next_to(t1, UP, buff=0.12)\n"
        "        title_mob = fit_arabic_text('عنوان', max_width=9.2, size=SIZE.main_title, max_lines=1, "
        "strict_single_line=True)\n"
        "        role_sub = fit_arabic_text('خبير', max_width=6.0, size=SIZE.card_title, weight='BOLD', max_lines=1, "
        "strict_single_line=True)\n"
        "        layout_portrait_shot(g, speaker, title_mob, role_sub)\n"
        "        cine(self, p, [(d, 'up'), (towers, 'up'), (l1, 'up')])\n"
    )
    good_ch = (
        "class S02Good(ShotScene):\n"
        "    def construct(self):\n"
        "        d = fit_arabic_text('15 تشرين الأول', max_width=2.45, size=28, max_lines=1, strict_single_line=True)\n"
        "        t1 = tower_3d(height=0.3, width=0.66, depth=0.38)\n"
        "        t2 = tower_3d(height=0.4, width=0.66, depth=0.38)\n"
        "        towers = VGroup(t1, t2).arrange(RIGHT, buff=0.98)\n"
        "        l1 = scaled_ar_label('84 مليون', max_width=1.28, size=24).next_to(t1, UP, buff=0.14)\n"
        "        title_mob = fit_arabic_text('عنوان', max_width=9.2, size=SIZE.main_title, max_lines=1, "
        "strict_single_line=True)\n"
        "        role_sub = ar_body_line('خبير', max_width=6.0, size=28, weight='NORMAL', max_lines=1, "
        "strict_single_line=True)\n"
        "        layout_portrait_shot(g, speaker, title_mob, role_sub)\n"
        "        cine(self, p, [(d, 'up'), (towers, 'up'), (l1, 'up')])\n"
    )
    write_files({"videos/demo/chapters/shots01_bad.py": bad_ch})
    bad_res = qc_local.audit_static_scene_and_rtl_ast(tmp_path / "videos" / "demo", repo_root=tmp_path)
    joined = "\n".join(bad_res["violations"])
    assert not bad_res["ok"]
    assert "max_lines=2" in joined
    assert "3D bar label max_width=1.65 exceeds safe mobile pitch budget" in joined
    assert "portrait subtitle role_sub (size=42) exceeds <= 2/3 of main_title" in joined
    assert "portrait subtitle role_sub (weight='BOLD')" in joined

    (tmp_path / "videos" / "demo" / "chapters" / "shots01_bad.py").unlink()
    write_files({"videos/demo/chapters/shots02_good.py": good_ch})
    good_res = qc_local.audit_static_scene_and_rtl_ast(tmp_path / "videos" / "demo", repo_root=tmp_path)
    assert good_res["ok"], good_res["violations"]


def test_freshness_static_still_projection_anim_only_vs_static_edits(tmp_path: Path):
    """Animation-only shot_helpers edits cause 0 false taint while static-mount and pre-return edits taint dependent
    clips.
    """
    repo, ep = tmp_path / "static_proj_repo", tmp_path / "static_proj_repo" / "videos" / "demo"
    for d in (repo / "components", ep / "chapters", ep / "clips"):
        d.mkdir(parents=True)
    git = lambda *args, t=1700000000: subprocess.run(  # noqa: E731
        ["git", *args],
        cwd=repo,
        check=True,
        capture_output=True,
        text=True,
        timeout=15,
        env={
            **os.environ,
            "GIT_AUTHOR_NAME": "t",
            "GIT_AUTHOR_EMAIL": "t@t",
            "GIT_COMMITTER_NAME": "t",
            "GIT_COMMITTER_EMAIL": "t@t",
            "GIT_AUTHOR_DATE": f"{t} +0000",
            "GIT_COMMITTER_DATE": f"{t} +0000",
        },
    )
    git("init")
    base_sh = (
        "def _cine_static_mount(scene, items): scene.add(*items)\n"
        "def _reveal_body(scene, items): return items\n"
        "def _cine_engine(scene, items, *, hold=0.85, live_beats=None, fg_motion=None):\n"
        "    x = len(items)\n"
        "    if not getattr(scene, 'animate_mode', False):\n"
        "        _cine_static_mount(scene, items)\n"
        "        return\n"
        "    _reveal_body(scene, items)\n"
        "def show_shot(scene, items, *, hold=0.85, live_beats=None, fg_motion=None):\n"
        "    return _cine_engine(scene, items, hold=hold, live_beats=live_beats, fg_motion=fg_motion)\n"
    )
    sh_path = repo / "components" / "shot_helpers.py"
    sh_path.write_text(base_sh, encoding="utf-8")
    (ep / "chapters" / "shots01_demo.py").write_text(
        "from components.shot_helpers import show_shot\nclass S01Demo:\n    def construct(self): show_shot(self, [])\n",
        encoding="utf-8",
    )
    (ep / "clips" / "ch01_S01Demo.png").write_bytes(b"png")
    git("add", ".")
    git("commit", "-m", "base", t=1700000000)
    anim_sh = (
        base_sh.replace("return items", "return list(items)")
        .replace("hold=0.85", "hold=1.25, live_beats_max_budget=None")
        .replace("fg_motion=fg_motion)", "fg_motion=fg_motion, live_beats_max_budget=live_beats_max_budget)")
        .replace("    _reveal_body(scene, items)", "    _reveal_body(scene, items)\n    eff = hold")
    )
    sh_path.write_text(anim_sh, encoding="utf-8")
    git("add", "components/shot_helpers.py")
    git("commit", "-m", "anim_only", t=1700000500)
    assert qc_local.check_clip_freshness(episode_dir=ep, repo_root=repo, strict=True, mtime_slack_s=60.0)["ok"] is True
    sh_path.write_text(anim_sh.replace("scene.add(*items)", "scene.add(items)"), encoding="utf-8")
    git("add", "components/shot_helpers.py")
    git("commit", "-m", "static_mount", t=1700001000)
    assert qc_local.check_clip_freshness(episode_dir=ep, repo_root=repo, strict=True, mtime_slack_s=60.0)["ok"] is False
    sh_path.write_text(anim_sh.replace("x = len(items)", "x = len(items) + 1"), encoding="utf-8")
    git("add", "components/shot_helpers.py")
    git("commit", "-m", "pre_return", t=1700001500)
    assert qc_local.check_clip_freshness(episode_dir=ep, repo_root=repo, strict=True, mtime_slack_s=60.0)["ok"] is False


def test_freshness_static_still_projection_fail_closed_guards():
    """Static-still projection fails closed on dynamic dispatch, star imports, and mutated module-level state."""

    def _changed(src_a: str, src_b: str, fn: str) -> tuple[bool, dict]:
        idx_a = qc_local._freshness_index_helper_module(ast.parse(src_a), src_text=src_a, lazy=True)
        idx_b = qc_local._freshness_index_helper_module(ast.parse(src_b), src_text=src_b, lazy=True)
        return qc_visual._freshness_helper_symbol_changed(fn, idx_b, idx_a, static_still=True), idx_b

    # 1) Dynamic dispatch (eval, dynamic getattr, globals()) fails closed
    dyn_a = (
        "def f(scene, k):\n    getattr(scene, k)()\n    if not getattr(scene, 'animate_mode', False): return\n"
        "    x = 1\n"
    )
    dyn_b = dyn_a.replace("x = 1", "x = 2")
    chg_dyn, idx_dyn = _changed(dyn_a, dyn_b, "f")
    assert chg_dyn is True and "f" in idx_dyn["static_fail_closed"]
    ev_a = "def f(scene):\n    eval('1')\n    if not getattr(scene, 'animate_mode', False): return\n    x = 1\n"
    chg_ev, idx_ev = _changed(ev_a, ev_a.replace("x = 1", "x = 2"), "f")
    assert chg_ev is True and "f" in idx_ev["static_fail_closed"]
    # 2) Star import fails closed across entire module
    star_a = (
        "from components.cards import *\ndef f(scene):\n    if not getattr(scene, 'animate_mode', False): return\n"
        "    x = 1\n"
    )
    chg_star, idx_star = _changed(star_a, star_a.replace("x = 1", "x = 2"), "f")
    assert chg_star is True and idx_star["has_star_import"] is True and "f" in idx_star["static_fail_closed"]
    # 3) Mutated module-level state (global statement and module container mutation) fails closed
    glob_a = (
        "STATE = 0\ndef f(scene):\n    global STATE\n    if not getattr(scene, 'animate_mode', False): return\n"
        "    STATE = 1\n"
    )
    chg_glob, idx_glob = _changed(glob_a, glob_a.replace("STATE = 1", "STATE = 2"), "f")
    assert chg_glob is True and "f" in idx_glob["static_fail_closed"]
    mut_a = "CACHE = []\ndef f(scene):\n    if not getattr(scene, 'animate_mode', False): return\n    CACHE.append(1)\n"
    chg_mut, idx_mut = _changed(mut_a, mut_a.replace("CACHE.append(1)", "CACHE.append(2)"), "f")
    assert chg_mut is True and "f" in idx_mut["static_fail_closed"]
    # 4) _freshness_expand_tainted respects static-only edges and falls back to full edges for fail-closed functions
    tainted_static = qc_visual._freshness_expand_tainted(
        {"anim_fn"},
        {"runner": {"static_fn"}, "anim_fn": set()},
        fail_closed_fns=set(),
        full_func_refs={"runner": {"static_fn", "anim_fn"}, "anim_fn": set()},
    )
    assert "runner" not in tainted_static
    tainted_fc = qc_visual._freshness_expand_tainted(
        {"anim_fn"},
        {"runner": {"static_fn"}, "anim_fn": set()},
        fail_closed_fns={"runner"},
        full_func_refs={"runner": {"static_fn", "anim_fn"}, "anim_fn": set()},
    )
    assert "runner" in tainted_fc


def test_freshness_episode_config_ast_filters_non_visual_symbols(tmp_path: Path):
    """AST-level episode_config.py freshness ignores non-visual metadata and invalidates only referencing shots."""
    repo = tmp_path / "repo"
    ep = repo / "videos" / "ep"
    ch_dir, clips_dir = ep / "chapters", ep / "clips"
    ch_dir.mkdir(parents=True)
    clips_dir.mkdir(parents=True)
    (ep / "episode_config.py").write_text(
        'LOCALIZED_DESCRIPTION_EN = "v1"\n'
        'PORTRAIT_REGISTRY = {"ali": "ali_v1.png"}\n'
        'TITLE_TAG = "v1"\n',
        encoding="utf-8",
    )
    (ch_dir / "shots01_demo.py").write_text(
        "from episode_config import PORTRAIT_REGISTRY\n"
        "class S01Portrait:\n"
        "    def construct(self):\n"
        "        return PORTRAIT_REGISTRY['ali']\n"
        "class S02Plain:\n"
        "    def construct(self):\n"
        "        return 'plain'\n",
        encoding="utf-8",
    )
    for name in ("ch01_S01Portrait.png", "ch01_S02Plain.png"):
        (clips_dir / name).write_bytes(b"PNG")
    git_env = {
        **os.environ,
        "GIT_AUTHOR_NAME": "t",
        "GIT_AUTHOR_EMAIL": "t@t",
        "GIT_COMMITTER_NAME": "t",
        "GIT_COMMITTER_EMAIL": "t@t",
        "GIT_AUTHOR_DATE": "2026-01-01T00:00:00Z",
        "GIT_COMMITTER_DATE": "2026-01-01T00:00:00Z",
    }
    for cmd in (["git", "init"], ["git", "add", "."], ["git", "commit", "-m", "base"]):
        subprocess.run(cmd, cwd=repo, env=git_env, check=True, capture_output=True)
    # 1) Non-visual metadata edit in episode_config.py leaves BOTH clips fresh
    (ep / "episode_config.py").write_text(
        'LOCALIZED_DESCRIPTION_EN = "v2 updated copy"\n'
        'PORTRAIT_REGISTRY = {"ali": "ali_v1.png"}\n'
        'TITLE_TAG = "v1"\n',
        encoding="utf-8",
    )
    env2 = {**git_env, "GIT_AUTHOR_DATE": "2026-01-01T00:05:00Z", "GIT_COMMITTER_DATE": "2026-01-01T00:05:00Z"}
    subprocess.run(["git", "add", "."], cwd=repo, env=env2, check=True, capture_output=True)
    subprocess.run(["git", "commit", "-m", "meta"], cwd=repo, env=env2, check=True, capture_output=True)
    res_meta = qc_local.check_clip_freshness(episode_dir=ep, repo_root=repo, strict=True)
    assert res_meta["ok"] is True and res_meta["stale_clips"] == []
    # 2) Visual PORTRAIT_REGISTRY edit invalidates ONLY S01Portrait, leaving S02Plain fresh
    (ep / "episode_config.py").write_text(
        'LOCALIZED_DESCRIPTION_EN = "v2 updated copy"\n'
        'PORTRAIT_REGISTRY = {"ali": "ali_v2.png"}\n'
        'TITLE_TAG = "v1"\n',
        encoding="utf-8",
    )
    env3 = {**git_env, "GIT_AUTHOR_DATE": "2026-01-01T00:10:00Z", "GIT_COMMITTER_DATE": "2026-01-01T00:10:00Z"}
    subprocess.run(["git", "add", "."], cwd=repo, env=env3, check=True, capture_output=True)
    subprocess.run(["git", "commit", "-m", "portrait"], cwd=repo, env=env3, check=True, capture_output=True)
    res_vis = qc_local.check_clip_freshness(episode_dir=ep, repo_root=repo, strict=True)
    stale_names = {Path(s).name for s in res_vis["stale_clips"]}
    assert res_vis["ok"] is False and stale_names == {"ch01_S01Portrait.png"}


@pytest.mark.requires_pil
def test_clip_ocr_default_on_and_episode_plugin_approved_terms(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, pil_image
):
    """audit_clips_directory defaults OCR on when tesseract exists, forwards EpisodePlugin terms, and records status."""
    from pipeline import media_selector

    ep = tmp_path / "videos" / "demo"
    clips_dir = ep / "clips"
    clips_dir.mkdir(parents=True)
    (ep / "episode.json").write_text(
        json.dumps(
            {
                "slug": "demo",
                "title_ar": "حلقة تجريبية",
                "approved_english_terms": ["SuperQi", "GTMI"],
                "approved_english_phrases": ["GovTech Maturity Index"],
            }
        ),
        encoding="utf-8",
    )
    img = pil_image.new("RGB", (1280, 720), (32, 34, 48))
    img.save(clips_dir / "ch01_S01Demo.png")
    seen_terms: list[tuple[str, ...]] = []

    def _fake_screen(_path, **kw):
        seen_terms.append(tuple(sorted(kw.get("approved_terms") or ())))
        return {"passed": True, "flags": [], "ocr_used": True}

    monkeypatch.setattr(media_selector, "screen_image_for_watermarks_and_logos", _fake_screen)
    monkeypatch.setattr(qc_local.shutil, "which", lambda n: "/usr/bin/tesseract" if n == "tesseract" else None)
    qc_local._CLIP_OCR_MEM_CACHE.clear()
    res_default = qc_local.audit_clips_directory(episode_dir=ep, repo_root=tmp_path)
    assert res_default["clip_ocr_status"] == "PASS"
    assert len(seen_terms) == 1
    assert {"superqi", "gtmi", "govtech maturity index"}.issubset(set(seen_terms[0]))
    # Explicit opt-out skips OCR cleanly
    res_optout = qc_local.audit_clips_directory(episode_dir=ep, repo_root=tmp_path, check_clip_ocr=False)
    assert res_optout["clip_ocr_status"] == "SKIPPED_OPT_OUT"
    assert len(seen_terms) == 1
    # Missing tesseract reports OCR_UNAVAILABLE
    monkeypatch.undo()
    monkeypatch.setattr(qc_local.shutil, "which", lambda _n: None)
    res_unavail = qc_local.audit_clips_directory(episode_dir=ep, repo_root=tmp_path)
    assert res_unavail["clip_ocr_status"] == "OCR_UNAVAILABLE"


@pytest.mark.requires_pil
@pytest.mark.requires_numpy
def test_outer_margin_backdrop_luminance_gate_and_numpy_pil_parity(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, np_mod, pil_image, pil_draw
):
    """Outer-margin backdrop luminance gate catches crushed dark borders and matches across NumPy and pure-PIL."""
    assert qc_local._CLIP_QC_DISK_CACHE_VERSION >= 4
    yy, xx = np_mod.mgrid[0:720, 0:1280]
    tex = ((xx + yy) % 5).astype(np_mod.uint8)
    # Bright center foreground on crushed near-black textured outer border (mean_luma >= 15, outer_margin < 10)
    dark_arr = np_mod.stack([3 + tex, 4 + tex, 7 + tex], axis=-1)
    dark_img = pil_image.fromarray(dark_arr, mode="RGB")
    pil_draw.Draw(dark_img).rectangle([240, 140, 1040, 580], fill=(220, 220, 230))
    m_np = qc_local._measure_clip_backdrop_metrics_from_image(dark_img)
    monkeypatch.setitem(sys.modules, "numpy", None)
    m_pil = qc_local._measure_clip_backdrop_metrics_from_image(dark_img)
    monkeypatch.undo()
    assert abs(m_np["outer_margin_luminance"] - m_pil["outer_margin_luminance"]) <= 0.15
    assert m_np["outer_margin_luminance"] < qc_local.CLIP_MIN_OUTER_MARGIN_LUMINANCE
    # Well-lit textured outer backdrop passes
    lit_arr = np_mod.stack([18 + tex * 2, 22 + tex * 2, 34 + tex * 2], axis=-1)
    lit_img = pil_image.fromarray(lit_arr, mode="RGB")
    pil_draw.Draw(lit_img).rectangle([240, 140, 1040, 580], fill=(220, 220, 230))
    m_lit = qc_local._measure_clip_backdrop_metrics_from_image(lit_img)
    assert m_lit["outer_margin_luminance"] >= qc_local.CLIP_MIN_OUTER_MARGIN_LUMINANCE
    # End-to-end audit_clips_directory rejects crushed dark border and passes well-lit border
    dark_ep, lit_ep = tmp_path / "videos" / "dark_ep", tmp_path / "videos" / "lit_ep"
    dark_dir, lit_dir = dark_ep / "clips", lit_ep / "clips"
    dark_dir.mkdir(parents=True)
    lit_dir.mkdir(parents=True)
    dark_img.save(dark_dir / "ch01_S01Dark.png")
    lit_img.save(lit_dir / "ch01_S01Lit.png")
    kw = dict(
        repo_root=tmp_path, check_clip_ocr=False, check_cicp=False, check_srgb_fallback=False, check_logo_palette=False
    )
    res_dark = qc_local.audit_clips_directory(episode_dir=dark_ep, **kw)
    assert any("outer_margin_luminance" in v for v in res_dark["violations"])
    res_lit = qc_local.audit_clips_directory(episode_dir=lit_ep, **kw)
    assert not any("outer_margin_luminance" in v for v in res_lit["violations"])


def test_sources_stdlib_validator_parity_freshness_and_strict_export(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, live_sources_payloads
):
    """Stdlib Draft-07 validator, unresolved parity, log freshness, and strict _audit_sources_export fail closed."""
    from pipeline import sources_tool as st

    monkeypatch.setitem(sys.modules, "jsonschema", None)
    errs: list[str] = []
    st._lint_jsonschema(REPO_ROOT / "plan" / "sources.schema.json", REPO_ROOT / "plan" / "sources.json", errs)
    assert errs == []
    bad_cat = live_sources_payloads.catalog_copy()
    bad_cat["updated_at"] = "not-a-date"
    bad_errs: list[str] = []
    st._lint_jsonschema(
        REPO_ROOT / "plan" / "sources.schema.json", REPO_ROOT / "plan" / "sources.json", bad_errs, catalog=bad_cat
    )
    assert bad_errs and "jsonschema validation failed" in bad_errs[0]
    ep = tmp_path / "videos" / "ep"
    ep.mkdir(parents=True)
    (ep / "script.txt").write_text("كلمة أولى ثانية ثالثة\n", encoding="utf-8")
    (ep / "episode.json").write_text(
        json.dumps({"script_filename": "script.txt", "verification": {"unresolved_item_numbers": [141, 145]}}),
        encoding="utf-8",
    )
    p_errs: list[str] = []
    st._lint_episode_unresolved_parity(ep, {"unresolved_claims": [{"item_number": 141}]}, p_errs)
    assert p_errs and "unresolved_item_numbers" in p_errs[0]
    log_p = ep / "ver.md"
    log_p.write_text("stale log without hash\n", encoding="utf-8")
    l_errs: list[str] = []
    st._lint_verification_log(str(log_p), set(), l_errs, ep_dir=ep)
    assert any("SHA-256" in e for e in l_errs) and any("word count" in e for e in l_errs)
    (tmp_path / "pipeline").mkdir(parents=True)
    (tmp_path / "pipeline" / "sources_tool.py").write_text("# stub\n", encoding="utf-8")

    def _fake_sources(args, **_kw):
        return (0, "https://example.org/p/1\n", "") if args == ["export-youtube"] else (1, "", "ERROR: bad")

    res = qc_delivery._audit_sources_export(tmp_path, sources_runner=_fake_sources)
    assert res["ok"] is False and any("ERROR: bad" in v for v in res["violations"])


def test_driver_word_cues_max_hold_and_topic_alignment_gates(tmp_path: Path, write_files, write_json):
    """_audit_driver_word_cues flags >35s single-shot holds and mismatched shot-topic narration windows."""
    ep = tmp_path / "videos" / "hold_demo"
    filler = " ".join(f"نص{i}" for i in range(25))
    narration = f"بداية الفصل سبع دوائر ومجالات عمل كثيرة {filler} سؤال الشركة والأنظمة."
    write_files({"script.txt": narration + "\n"}, root=ep)
    write_json(ep / "script_segments.json", {"segments": [{"segment_id": "seg_0001", "chapter": 8, "ar": narration}]})
    drv = (
        'CH08_WORD_CUES = [("s55.seven_fields", "سبع دوائر", 0.0), ("s60.transferred", "سؤال الشركة", 42.0)]\n'
        "class Chapter08:\n    SHOTS = (_s08.S55SevenDirectorates, _s08.S60StandaloneOrMerged)\n"
    )
    write_files({"chapters/drivers.py": drv}, root=ep)
    res = qc_delivery._audit_driver_word_cues(ep, "videos/hold_demo", strict_max_hold=True)
    joined = "\n".join(res["violations"])
    assert res["ok"] is False and "max-hold" in joined and "S60StandaloneOrMerged" in joined


def test_episode_facts_sanad_gtmi_group_and_shot_deps_ast_parity(tmp_path: Path, write_files, write_json):
    """Episode facts gate rejects outdated Sanad MP title & Iraq Group B; shot_deps AST gate catches missing modules."""
    ep = tmp_path / "videos" / "iraq-digital-govt"
    write_files(
        {
            "chapters/shots10_obstacles.py": (
                "from episode_facts import EPISODE_FACTS\n"
                "class S86SameSlogan:\n    def construct(self): return 'النائب مصطفى سند'\n"
            ),
            "chapters/shots13_gtmi.py": (
                "from episode_facts import GTMI_IRAQ_SCORE\n"
                "class S108SaudiJordan:\n    def construct(self): return ('العراق · الفئة B', GTMI_IRAQ_SCORE)\n"
            ),
            "chapters/drivers.py": (
                "from chapters import shots10_obstacles as _s10\n"
                "from chapters import shots11_data as _s11\n"
                "class Chapter11:\n    SHOTS = (_s10.S86SameSlogan, _s11.S88FearNotTransfer)\n"
            ),
        },
        root=ep,
    )
    write_json(ep / "episode.json", {"chapters": [{"scene": "Chapter11", "shot_deps": ["chapters/shots11_data.py"]}]})
    facts_res = qc_local.check_episode_facts_caveats(episode_dir=ep, repo_root=tmp_path)
    joined = "\n".join(facts_res["violations"])
    assert facts_res["ok"] is False and "النائب مصطفى سند" in joined and "الفئة B" in joined
    deps_res = qc_delivery._audit_episode_shot_deps_parity(ep, "videos/iraq-digital-govt")
    assert deps_res["ok"] is False and any("shots10_obstacles.py" in v for v in deps_res["violations"])
    live_ep = REPO_ROOT / "videos" / "iraq-digital-govt"
    assert qc_delivery._audit_episode_shot_deps_parity(live_ep, "videos/iraq-digital-govt")["ok"] is True


def test_zero_production_exec_eval_and_direct_cues_boundary_import(repo_ast_cache):
    """Production pipeline/ and components/ ASTs have zero exec()/eval(); qc_local uses components.cues directly."""
    from components import cues

    hits: list[str] = []
    for folder in ("pipeline", "components"):
        for py_path in sorted((REPO_ROOT / folder).rglob("*.py")):
            tree = repo_ast_cache.get_tree(py_path)
            for node in ast.walk(tree):
                if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id in ("exec", "eval"):
                    hits.append(f"{py_path.relative_to(REPO_ROOT)}:{node.lineno}:{node.func.id}")
    assert hits == [], f"Forbidden exec/eval in production code: {hits}"
    assert qc_local.next_shot_boundary is cues.next_shot_boundary
    assert qc_delivery.next_shot_boundary is cues.next_shot_boundary
    assert not hasattr(qc_local, "_load_shot_boundary_helpers")


def test_end_screen_ttml_rejects_doctype_and_entity_declarations(tmp_path: Path):
    """_validate_end_screen_ttml_cues rejects XML DOCTYPE and ENTITY declarations cleanly."""
    from pipeline import localization_and_publish as lap

    payloads = (
        '<!DOCTYPE tt SYSTEM "http://evil.example/dtd"><tt xmlns="http://www.w3.org/ns/ttml"/>',
        '<!ENTITY xxe SYSTEM "file:///etc/passwd"><tt xmlns="http://www.w3.org/ns/ttml"/>',
    )
    for idx, xml_body in enumerate(payloads):
        ttml_file = tmp_path / f"bad_{idx}.ttml"
        ttml_file.write_text(xml_body, encoding="utf-8")
        errs: list[str] = []
        lap._validate_end_screen_ttml_cues(ttml_file, 10.0, f"bad_{idx}", errs)
        assert errs and any("DOCTYPE/ENTITY" in e for e in errs), errs


def test_common_json_io_and_stable_digest_helpers(tmp_path: Path):
    """read_json_file, atomic_write_json (0644 + trailing newline), and stable_json_digest behave deterministically."""
    from pipeline import common

    out = common.atomic_write_json(tmp_path / "sub" / "state.json", {"b": 2, "a": "عراق"}, sort_keys=True)
    raw = out.read_text(encoding="utf-8")
    assert raw.endswith("\n") and "عراق" in raw
    assert (out.stat().st_mode & 0o777) == 0o644
    assert common.read_json_file(out) == {"a": "عراق", "b": 2}
    d1 = common.stable_json_digest({"x": 1, "y": [2, 3]})
    d2 = common.stable_json_digest({"y": [2, 3], "x": 1})
    assert d1 == d2 and len(d1) == 24
    assert len(common.stable_json_digest({"x": 1}, length=12)) == 12


def test_single_pass_inspection_and_loudness_signal_integrity_parity(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    """Single-pass inspection and loudness() both emit all 5 signal-integrity keys and fail export QC on defects."""
    import math

    sample = tmp_path / "stereo.mp4"
    sample.write_bytes(b"mp4")
    cmd_on = " ".join(qc_core.build_single_pass_inspection_cmd(sample, has_audio=True, include_loudness=True))
    cmd_off = " ".join(qc_core.build_single_pass_inspection_cmd(sample, has_audio=True, include_loudness=False))
    assert "aphasemeter=video=0" in cmd_on and "astats=metadata=1:reset=0" in cmd_on
    assert "aphasemeter=video=0" not in cmd_off and "astats=metadata=1:reset=0" not in cmd_off
    sine = [0.25 * math.sin(2.0 * math.pi * 440.0 * i / 48000.0) for i in range(48000)]
    inv_err = _synth_audio_qc_stderr(sine, [-x for x in sine])
    fake_proc = SimpleNamespace(returncode=0, stdout="", stderr=inv_err)
    monkeypatch.setattr(qc_core, "run_subprocess", lambda *_a, **_kw: fake_proc)
    ld_fallback = qc_core.loudness(sample)

    def _fake_stream(_cmd, _chunk, *, stderr_chunks=None, returncode_out=None, **_kw):
        if stderr_chunks is not None:
            stderr_chunks.append(inv_err.encode("utf-8"))
        if returncode_out is not None:
            returncode_out.append(0)
        yield bytes(160 * 90 * 3)

    monkeypatch.setattr(qc_core, "stream_subprocess_chunks", _fake_stream)
    monkeypatch.setattr(
        qc_core, "analyze_rgb_frames", lambda gen, **_kw: (list(gen), {"pass": True, "frames_analyzed": 1})[1]
    )
    insp = qc_core.run_video_inspection_single_pass(sample, total=2.0, has_audio=True, include_loudness=True)
    ld_single = insp["loudness"]
    fmt = {"duration": "2.0", "bit_rate": "10000000", "size": "2500000", "format_name": "mov,mp4"}
    v = {
        "codec_name": "h264", "pix_fmt": "yuv420p", "width": 1920, "height": 1080, "r_frame_rate": "60/1",
        "duration": "2.0", "color_space": "bt709", "color_primaries": "bt709",
        "color_transfer": "bt709", "color_range": "tv",
    }
    au = {"codec_name": "aac", "sample_rate": "48000", "channels": 2, "duration": "2.0"}
    for ld_obj in (ld_fallback, ld_single):
        for k in ("phase_correlation_mean", "dc_offset", "flat_factor", "peak_level_db", "is_silent"):
            assert k in ld_obj
        assert ld_obj["phase_correlation_mean"] < -0.5 and ld_obj["is_silent"] is False
        issues, _ = qc_core.evaluate_export_encoding(fmt, v, au, loudness_info=ld_obj, check_bitrate=False)
        assert any("audio_phase_correlation" in msg for _, msg in issues)


def test_export_loudness_lazy_format_handles_silent_and_nonfinite_metrics(make_ffprobe_payload):
    """_check_export_loudness never raises TypeError on None/-inf/nan and preserves passing detail format."""
    payload = make_ffprobe_payload(1920, 1080, 60, 10_000_000, hevc=False)
    for bad_ld in (
        {"lufs": -70.0, "true_peak": float("-inf")},
        {"lufs": None, "true_peak": None},
        {"lufs": float("nan"), "true_peak": float("-inf")},
    ):
        issues, rep = qc_core.evaluate_export_encoding(payload, loudness_info=bad_ld, check_bitrate=False)
        assert rep["checks"]["audio_loudness"]["ok"] is False
        loud_msgs = [m for _, m in issues if m.startswith("audio_loudness:")]
        assert loud_msgs and all("None dBTP" not in m for m in loud_msgs)
    ok_issues, ok_rep = qc_core.evaluate_export_encoding(
        payload, loudness_info={"lufs": -14.0, "true_peak": -1.5, "lra": None}, check_bitrate=False
    )
    assert ok_rep["checks"]["audio_loudness"]["ok"] is True
    assert "-14.00 LUFS / -1.50 dBTP" in ok_rep["checks"]["audio_loudness"]["detail"]
    assert not any("audio_loudness" in m for _, m in ok_issues)


def test_audit_dubbing_stems_duration_parity_and_expected_master_drift(tmp_path: Path):
    """audit_dubbing_stems rejects inter-stem spread > 0.017s, master drift, and missing duration when expected."""
    stems_dir = tmp_path / "stems"
    stems_dir.mkdir()
    for name in qc_core.REQUIRED_DUBBING_STEMS:
        (stems_dir / name).write_bytes(b"RIFF")
    ok_loud = {
        "dialogue_ar_iq.wav": {"integrated_lufs": -14.0, "true_peak_dbtp": -1.5, "is_silent": False},
        "me_stem_48khz.wav": {"integrated_lufs": -35.0, "true_peak_dbtp": -18.0, "is_silent": False},
        "sfx_bus_48khz.wav": {"integrated_lufs": float("-inf"), "true_peak_dbtp": float("-inf"), "is_silent": True},
    }
    pcm = {"codec_name": "pcm_s24le", "sample_rate": "48000", "channels": 2}
    aligned = lambda _p: ({"duration": "5.000"}, None, {**pcm, "duration": "5.000"})
    meas = lambda p: ok_loud[p.name]
    ok_res = qc_core.audit_dubbing_stems(stems_dir, probe_fn=aligned, loudness_fn=meas, expected_duration_s=5.0)
    assert ok_res["ok"] is True
    durs = {"dialogue_ar_iq.wav": "6.0", "me_stem_48khz.wav": "2.0", "sfx_bus_48khz.wav": "1.0"}
    drift_probe = lambda p: ({"duration": durs[p.name]}, None, {**pcm, "duration": durs[p.name]})
    spread_res = qc_core.audit_dubbing_stems(stems_dir, probe_fn=drift_probe, loudness_fn=meas)
    assert spread_res["ok"] is False and any("duration parity drift" in v for v in spread_res["violations"])
    exp_res = qc_core.audit_dubbing_stems(stems_dir, probe_fn=aligned, loudness_fn=meas, expected_duration_s=5.5)
    assert exp_res["ok"] is False and any("deviates from expected master duration" in v for v in exp_res["violations"])
    no_dur_probe = lambda _p: ({}, None, pcm)
    miss_res = qc_core.audit_dubbing_stems(stems_dir, probe_fn=no_dur_probe, loudness_fn=meas, expected_duration_s=5.0)
    assert miss_res["ok"] is False and any("missing or invalid duration" in v for v in miss_res["violations"])


def test_silent_audio_is_silent_propagation_and_qc_fallback(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, make_ffprobe_payload
):
    """Digital silence propagates is_silent through localization_and_publish and skips false clipping/phase errors."""
    from pipeline import localization_and_publish as lp

    fake_mp4 = tmp_path / "silent_master.mp4"
    fake_mp4.write_bytes(b"ftyp")
    silent_raw = {
        "integrated_lufs": float("-inf"),
        "true_peak_dbtp": float("-inf"),
        "lra_lu": 0.0,
        "short_term_max_lufs": float("-inf"),
        "momentary_max_lufs": float("-inf"),
        "lra_applicable": False,
        "phase_correlation_mean": None,
        "dc_offset": 0.0,
        "flat_factor": 100.0,
        "peak_level_db": None,
        "is_silent": True,
        "parsed": True,
    }
    monkeypatch.setattr(qc_core, "measure_loudness", lambda *_a, **_kw: dict(silent_raw))
    errors: list[str] = []
    fixes: list[str] = []
    loudness_info, *_rest = lp._collect_master_loudness_info(
        fake_mp4, {"codec_type": "audio", "channels": 2}, errors=errors, fixes=fixes
    )
    assert errors == [] and loudness_info is not None and loudness_info["is_silent"] is True

    probe = make_ffprobe_payload(1920, 1080, 42, 12_000_000, hevc=False)
    rep_prop = qc_local.evaluate_export_media(probe, loudness_info=loudness_info, profile="facebook-1080p60")
    assert rep_prop["ok"] is False
    assert rep_prop["checks"]["audio_loudness"]["ok"] is False
    assert rep_prop["checks"]["audio_dc_offset"]["ok"] is True
    assert "audio_clipping" not in rep_prop["checks"]
    assert "audio_phase_correlation" not in rep_prop["checks"]

    # Direct callers omitting is_silent still infer silence from non-finite or <= -70.0 LUFS
    for silent_lufs in (float("-inf"), -70.0, -85.0):
        no_flag = {
            "lufs": silent_lufs,
            "true_peak": float("-inf"),
            "lra_applicable": False,
            "phase_correlation_mean": -1.0,
            "dc_offset": 0.0,
            "flat_factor": 100.0,
            "peak_level_db": None,
        }
        rep_fb = qc_local.evaluate_export_media(probe, loudness_info=no_flag, profile="facebook-1080p60")
        assert rep_fb["ok"] is False
        assert rep_fb["checks"]["audio_loudness"]["ok"] is False
        assert rep_fb["checks"]["audio_dc_offset"]["ok"] is True
        assert "audio_clipping" not in rep_fb["checks"]
        assert "audio_phase_correlation" not in rep_fb["checks"]


def test_audit_deliver_fail_closed_defaults_and_makefile_hydrate_target(
    monkeypatch: pytest.MonkeyPatch, repo_ast_cache
):
    """Verify --audit-deliver enforces hydration and clip OCR by default with opt-outs and Makefile hydrate-assets."""
    monkeypatch.setattr(qc_local.shutil, "which", lambda _name: None)
    deliver_args = qc_local.parse_args(["--audit-deliver"])
    assert deliver_args.require_hydrated is True and deliver_args.check_clip_ocr is True
    opt_out_args = qc_local.parse_args(["--audit-deliver", "--no-require-hydrated", "--no-check-clip-ocr"])
    assert opt_out_args.require_hydrated is False and opt_out_args.check_clip_ocr is False
    clips_args = qc_local.parse_args(["--audit-clips"])
    assert clips_args.require_hydrated is False
    makefile_text = repo_ast_cache.get_text(REPO_ROOT / "Makefile")
    assert "hydrate-assets:" in makefile_text
    assert "pipeline/media_selector.py --hydrate-local" in makefile_text


def test_ast_guard_no_direct_shutil_copy2_or_pid_temp_filenames(repo_ast_cache):
    """Enforce zero direct shutil.copy2 outside pipeline/common.py and zero os.getpid()-based temp paths."""
    for sub in ("pipeline", "components"):
        for py_path in sorted((REPO_ROOT / sub).glob("*.py")):
            rel = py_path.relative_to(REPO_ROOT).as_posix()
            tree = repo_ast_cache.get_tree(py_path)
            for node in ast.walk(tree):
                if isinstance(node, ast.Call):
                    fn = node.func
                    if (
                        rel != "pipeline/common.py"
                        and isinstance(fn, ast.Attribute)
                        and fn.attr == "copy2"
                        and isinstance(fn.value, ast.Name)
                        and fn.value.id == "shutil"
                    ):
                        pytest.fail(f"{rel}:{node.lineno}: direct shutil.copy2() forbidden outside pipeline/common.py")
                    if (
                        isinstance(fn, ast.Attribute)
                        and fn.attr == "getpid"
                        and isinstance(fn.value, ast.Name)
                        and fn.value.id == "os"
                    ):
                        pytest.fail(f"{rel}:{node.lineno}: PID-only temp filename via os.getpid() is forbidden")
                elif isinstance(node, ast.ImportFrom) and node.module == "shutil" and rel != "pipeline/common.py":
                    if any(a.name == "copy2" for a in node.names):
                        pytest.fail(f"{rel}:{node.lineno}: shutil.copy2 import forbidden outside pipeline/common.py")


def test_freshness_classdef_plain_import_and_tuple_const_narrowing_and_fail_closed(tmp_path: Path):
    """ClassDef, plain ast.Import, and tuple-const assignments narrow cleanly while unsafe constructs fail closed."""
    repo, ep, _git = _setup_freshness_git_repo(tmp_path)
    (repo / "components" / "cards.py").write_text(
        "import math\n"
        "A_VAL, B_VAL = 0.1, -0.2\n"
        "class RTLGrid:\n"
        "    def layout(self): return A_VAL\n"
        "def editorial_line(): return RTLGrid().layout()\n"
        "def editorial_list(): return editorial_line()\n"
        "def unused_card(): return B_VAL + math.pi\n",
        encoding="utf-8",
    )
    _git("add", "components/cards.py")
    _git("commit", "-m", "baseline class/import/tuple", ts="1700000100 +0000")
    # Re-touch clips so they are fresh at baseline
    for png in (ep / "clips").glob("*.png"):
        png.write_bytes(b"PNG2")
    _git("add", ".")
    _git("commit", "-m", "refresh clips", ts="1700000200 +0000")

    # 1) Editing B_VAL in tuple-const + adding plain `import re` used only by unused_card leaves S01/S02/S04 fresh
    (repo / "components" / "cards.py").write_text(
        "import math\n"
        "import re\n"
        "A_VAL, B_VAL = 0.1, -0.9\n"
        "class RTLGrid:\n"
        "    def layout(self): return A_VAL\n"
        "def editorial_line(): return RTLGrid().layout()\n"
        "def editorial_list(): return editorial_line()\n"
        "def unused_card(): return (B_VAL, math.pi, re.I)\n",
        encoding="utf-8",
    )
    _git("add", "components/cards.py")
    _git("commit", "-m", "edit B_VAL and plain import", ts="1700001000 +0000")
    res_tuple_imp = qc_local.check_clip_freshness(episode_dir=ep, repo_root=repo, strict=True, mtime_slack_s=60.0)
    assert res_tuple_imp["ok"] is True and res_tuple_imp["stale_shots"] == []

    # 2) Editing RTLGrid ClassDef narrows ONLY to callers of editorial_line/editorial_list (S01, S02), not S03/S04
    (repo / "components" / "cards.py").write_text(
        "import math\n"
        "import re\n"
        "A_VAL, B_VAL = 0.1, -0.9\n"
        "class RTLGrid:\n"
        "    def layout(self): return A_VAL + 1\n"
        "def editorial_line(): return RTLGrid().layout()\n"
        "def editorial_list(): return editorial_line()\n"
        "def unused_card(): return (B_VAL, math.pi, re.I)\n",
        encoding="utf-8",
    )
    _git("add", "components/cards.py")
    _git("commit", "-m", "edit RTLGrid", ts="1700002000 +0000")
    res_cls = qc_local.check_clip_freshness(episode_dir=ep, repo_root=repo, strict=True, mtime_slack_s=60.0)
    assert res_cls["ok"] is False and sorted(res_cls["stale_shots"]) == ["ch01_S01Direct.png", "ch01_S02Transitive.png"]

    # 3) Fail-closed safety cases: decorated class, metaclass, class-body side effect, star import -> other_nodes
    for unsafe_src in (
        "@dec\nclass C:\n    pass\n",
        "class C(metaclass=Meta):\n    pass\n",
        "class C:\n    register_side_effect()\n",
        "from components.tokens import *\n",
    ):
        idx = qc_local._freshness_index_helper_module(ast.parse(unsafe_src), src_text=unsafe_src, lazy=False)
        assert len(idx["other_nodes"]) == 1, f"Expected fail-closed other_nodes for: {unsafe_src!r}"


def test_freshness_content_hash_dedup_and_lazy_single_pass_parity(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    """Distinct commits with identical helper blobs index once via content hash, and lazy projection matches eager."""
    for legacy_name in (
        "_freshness_strip_anim_kwargs_copy",
        "_freshness_strip_unused_anim_params",
        "_freshness_func_fail_closed",
        "_freshness_project_static_still_func",
    ):
        assert not hasattr(qc_local, legacy_name), f"Superseded multi-pass helper still present: {legacy_name}"

    # 1) Content-hash deduplication across distinct commits with identical components/cards.py blob
    repo, ep, _git = _setup_freshness_git_repo(tmp_path)
    (ep / "clips" / "ch01_S01Direct.png").write_bytes(b"PNG_A")
    _git("add", ".")
    _git("commit", "-m", "commit_a", ts="1700000100 +0000")
    (ep / "clips" / "ch01_S02Transitive.png").write_bytes(b"PNG_B")
    _git("add", ".")
    _git("commit", "-m", "commit_b", ts="1700000200 +0000")
    (repo / "components" / "cards.py").write_text(
        "CONST_A = 1\n\ndef editorial_line():\n    return 42\n\ndef editorial_list():\n    return editorial_line()\n\n"
        "def unused_card():\n    return 2\n",
        encoding="utf-8",
    )
    _git("add", "components/cards.py")
    _git("commit", "-m", "edit_cards", ts="1700001000 +0000")
    orig_index = qc_local._freshness_index_helper_module
    cards_index_calls = 0

    def _counting_index(tree, *, src_text=None, lazy=False):
        nonlocal cards_index_calls
        if src_text and "def editorial_line():" in src_text:
            cards_index_calls += 1
        return orig_index(tree, src_text=src_text, lazy=lazy)

    monkeypatch.setattr(qc_visual, "_freshness_index_helper_module", _counting_index)
    res = qc_local.check_clip_freshness(episode_dir=ep, repo_root=repo, strict=True, mtime_slack_s=60.0)
    assert res["ok"] is False and sorted(res["stale_shots"]) == ["ch01_S01Direct.png", "ch01_S02Transitive.png"]
    # 1 call for current cards.py + 1 call for the shared historical blob across commit_a & commit_b (not 3!)
    assert cards_index_calls == 2, f"Expected 2 index calls (1 cur + 1 deduped hist), got {cards_index_calls}"

    # 2) Lazy vs eager single-pass projection parity on changed and unchanged functions
    src_a = (
        "def unchanged_fn(scene):\n"
        "    if not getattr(scene, 'animate_mode', False): return 1\n"
        "    return 2\n"
        "def changed_anim(scene, *, hold=0.5):\n"
        "    if not getattr(scene, 'animate_mode', False): return 10\n"
        "    return hold\n"
        "def changed_static(scene):\n"
        "    return 100\n"
    )
    src_b = src_a.replace("hold=0.5", "hold=1.5").replace("return 100", "return 200")
    eager_a = orig_index(ast.parse(src_a), src_text=src_a, lazy=False)
    eager_b = orig_index(ast.parse(src_b), src_text=src_b, lazy=False)
    lazy_a = orig_index(ast.parse(src_a), src_text=src_a, lazy=True)
    lazy_b = orig_index(ast.parse(src_b), src_text=src_b, lazy=True)
    assert lazy_a["_static_projected"] == set() and lazy_b["_static_projected"] == set()
    for fn in ("unchanged_fn", "changed_anim", "changed_static"):
        e_chg = qc_visual._freshness_helper_symbol_changed(fn, eager_b, eager_a, static_still=True)
        l_chg = qc_visual._freshness_helper_symbol_changed(fn, lazy_b, lazy_a, static_still=True)
        assert e_chg == l_chg, f"Parity mismatch for {fn}"
    # unchanged_fn short-circuits on source segment and never materializes static projection
    assert "unchanged_fn" not in lazy_b["_static_projected"]
    assert {"changed_anim", "changed_static"} <= lazy_b["_static_projected"]


def test_fail_closed_deliver_caption_parity_component_lint_rtl_and_ocr(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, write_files, make_png_bytes, repo_ast_cache
):
    """Verify fail-closed --audit-deliver + --static-only, caption parity & 1-cue dur/CPS, component lint_ignore,
    RTL/portrait AST guard, and fail-closed _audit_clips_ocr_screening default."""
    import importlib.util

    from pipeline import captions, media_selector

    # 1) Dead waivers removed from episode.json and qc_local
    ep_json = repo_ast_cache.get_json(REPO_ROOT / "videos" / "iraq-digital-govt" / "episode.json")
    assert "legacy_end_of_shot_deserts" not in ep_json
    assert not hasattr(qc_local, "_CANONICAL_VISUAL_MODULES_BASELINE_TS")
    assert not hasattr(qc_local, "_LEGACY_END_OF_SHOT_DESERTS")

    # 2) --audit-deliver vs --static-only CLI defaults and fail-closed missing manim/ffmpeg/tesseract
    monkeypatch.setattr(qc_local.shutil, "which", lambda _n: None)
    args_deliv = qc_local.parse_args(["--audit-deliver"])
    args_static = qc_local.parse_args(["--audit-deliver", "--static-only"])
    assert args_deliv.check_clip_ocr is True and args_deliv.static_only is False
    assert args_static.check_clip_ocr is False and args_static.static_only is True

    real_find_spec = importlib.util.find_spec
    monkeypatch.setattr(
        importlib.util, "find_spec",
        lambda name, *a, **kw: None if name == "manim" else real_find_spec(name, *a, **kw),
    )
    ui_strict = qc_delivery._audit_ui_track_boundaries_and_overrides(
        repo_root=REPO_ROOT, require_runtime_components=True
    )
    assert ui_strict["ok"] is False and any("manim" in v.lower() for v in ui_strict["violations"])

    ep_std = tmp_path / "videos" / "std_ep"
    (ep_std / "captions").mkdir(parents=True)
    captions.write_ttml(
        [{"start": 0.0, "end": 2.0, "lines": ["اختبار عربي"]}],
        ep_std / "captions" / "captions.ar.ttml",
        language="ar",
        apply_rtl=True,
    )
    captions.write_ttml(
        [{"start": 0.0, "end": 2.0, "lines": ["English test"]}],
        ep_std / "captions" / "captions.en.ttml",
        language="en",
        apply_rtl=False,
    )
    std_fail = qc_local.check_standards_readiness(
        episode_dir=ep_std, repo_root=tmp_path, require_runtime_encoders=True, require_runtime_components=True,
    )
    assert std_fail["ok"] is False
    joined_std = "\n".join(std_fail["violations"]).lower()
    assert "manim" in joined_std and "libx265" in joined_std and "aac" in joined_std

    # 3) _audit_clips_ocr_screening fails closed by default on missing tesseract AND missing traineddata
    clip = tmp_path / "ch01_S01Demo.png"
    clip.write_bytes(make_png_bytes(1280, 720))
    v_miss_bin: list[str] = []
    qc_visual._audit_clips_ocr_screening([clip], v_miss_bin, [])
    assert any("tesseract" in v.lower() for v in v_miss_bin)
    monkeypatch.setattr(qc_local.shutil, "which", lambda n: "/usr/bin/tesseract" if n == "tesseract" else None)
    monkeypatch.setattr(
        media_selector,
        "_get_tesseract_langs",
        lambda **_kw: (_ for _ in ()).throw(RuntimeError("missing multi-script tesseract traineddata pack(s): ara")),
    )
    v_miss_lang: list[str] = []
    qc_visual._audit_clips_ocr_screening([clip], v_miss_lang, [])
    assert any("traineddata" in v.lower() or "ocr_unavailable" in v.lower() for v in v_miss_lang)
    v_opt, w_opt = [], []
    qc_visual._audit_clips_ocr_screening([clip], v_opt, w_opt, strict_ocr=False)
    assert v_opt == [] and any("traineddata" in w.lower() for w in w_opt)

    # 4) check_captions_readability: universal 1-cue duration/CPS + cross-format SRT/VTT/TTML parity
    cap_dir = tmp_path / "cap_parity"
    cap_dir.mkdir()
    # 1-cue SRT violating min duration (0.3s < 0.833s) must now FAIL (no len(cues) <= 2 skip)
    (cap_dir / "captions.en.srt").write_text("1\n00:00:00,000 --> 00:00:00,300\nShort cue\n", encoding="utf-8")
    rep_short = qc_local.check_captions_readability(cap_dir)
    assert rep_short["ok"] is False and any("duration" in v.lower() for v in rep_short["violations"])
    # Matching SRT + VTT + TTML passes; drifting timestamp or altered text fails parity
    base_cues = [{"start": 0.0, "end": 2.0, "lines": ["Hello Iraq"]}]
    captions.write_srt(base_cues, cap_dir / "captions.en.srt")
    captions.write_vtt(base_cues, cap_dir / "captions.en.vtt", language="en")
    captions.write_ttml(base_cues, cap_dir / "captions.en.ttml", language="en", apply_rtl=False)
    assert qc_local.check_captions_readability(cap_dir)["ok"] is True
    captions.write_srt([{"start": 0.0, "end": 2.5, "lines": ["Hello Iraq"]}], cap_dir / "captions.en.srt")
    rep_drift = qc_local.check_captions_readability(cap_dir)
    assert rep_drift["ok"] is False and any("timestamp drift" in v.lower() for v in rep_drift["violations"])
    captions.write_srt([{"start": 0.0, "end": 2.0, "lines": ["Altered text"]}], cap_dir / "captions.en.srt")
    rep_txt = qc_local.check_captions_readability(cap_dir)
    assert rep_txt["ok"] is False and any("text mismatch" in v.lower() for v in rep_txt["violations"])

    # 5) _audit_hero_lint_ignore_bypasses covers components/*.py (passes live, fails unauthorized component bypass)
    live_viols, _ = qc_delivery._audit_hero_lint_ignore_bypasses(
        REPO_ROOT / "videos" / "iraq-digital-govt" / "chapters", REPO_ROOT
    )
    assert live_viols == [], live_viols
    write_files({
        "comp_lint/videos/demo/chapters/shots01_ok.py": "class S01(ShotScene):\n    def construct(self): pass\n",
        "comp_lint/components/cards.py": "def bad_card(mob):\n    mob.lint_ignore = True\n    return mob\n",
    })
    comp_viols, _ = qc_delivery._audit_hero_lint_ignore_bypasses(
        tmp_path / "comp_lint" / "videos" / "demo" / "chapters", tmp_path / "comp_lint"
    )
    assert any("unauthorized component FrameLinter" in v for v in comp_viols)

    # 6) RTL/portrait AST guard rejects portrait_side='LEFT' and rtl=False on RTL builders
    write_files({
        "rtl_guard/videos/demo/chapters/shots01_bad.py": (
            "class S01Bad(ShotScene):\n"
            "    def construct(self):\n"
            "        layout_portrait_shot(g, sp, title, portrait_side='LEFT')\n"
            "        speedometer_gauge(60.0, 'اختبار', rtl=False)\n"
        ),
    })
    rtl_res = qc_local.audit_static_scene_and_rtl_ast(
        tmp_path / "rtl_guard" / "videos" / "demo", repo_root=tmp_path / "rtl_guard"
    )
    rtl_joined = "\n".join(rtl_res["violations"])
    assert rtl_res["ok"] is False
    assert "portrait_side='LEFT'" in rtl_joined
    assert "speedometer_gauge(..., rtl=False)" in rtl_joined


def test_qc_monotonic_cues_boundary_truncation_portraits_and_ocr_default(tmp_path: Path, monkeypatch, write_files):
    """Verify QC catches inverted cues, premature boundary truncation, portrait boxes, and fail-closed clip OCR."""
    write_files({
        "mono_demo/chapters/shots06_bad.py": (
            "class S40Bad:\n"
            "    def construct(self):\n"
            "        cine(self, p, [(a, 'right', 's40.late'), (b, 'up', 's40.early')])\n"
        ),
    })
    bundle = {"aligned": {"ch06": {"s40.early": {"start": 10.0}, "s40.late": {"start": 20.0}}}, "ch_cues": {}}
    _chk, mono_viols = qc_delivery._audit_shot_cue_monotonicity(tmp_path / "mono_demo", bundle)
    assert any("non-monotonic" in v or "late opening" in v for v in mono_viols)

    trunc_aligned = {
        "ch06": {
            "s37.no_start": {"start": 44.54},
            "bridge.s37_invention": {"start": 46.65},
            "s38.adviser": {"start": 52.39},
        }
    }
    _bchk, trunc_viols = qc_delivery._audit_retention_shot_boundaries("drivers.py", ["ch06"], {}, trunc_aligned)
    assert any("premature next_shot_boundary truncation" in v for v in trunc_viols)

    boxes = episode.load_episode_plugin("iraq-digital-govt").portrait_shot_boxes
    assert len(boxes) >= 18
    assert len(boxes["S40TwoStories"]) == 2 and len(boxes["S86SameSlogan"]) == 2
    assert len(boxes["S93bAhmedKazem"]) == 1

    monkeypatch.setattr(qc_local.shutil, "which", lambda _name: None)
    assert qc_local.parse_args(["--audit-clips"]).check_clip_ocr is True
    assert qc_local.parse_args(["--audit-clips", "--no-check-clip-ocr"]).check_clip_ocr is False







