"""Wave 17A import-boundary, decoupling, thin-template, episode-config & 8K60 cadence tests."""
from __future__ import annotations

import ast
import json
import os
import subprocess
import sys
import tomllib
from pathlib import Path
from types import SimpleNamespace

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
PIPELINE_DIR = REPO_ROOT / "pipeline"
TEMPLATE_DIR = REPO_ROOT / "template"


def _iter_pipeline_py_files() -> list[Path]:
    return sorted(p for p in PIPELINE_DIR.glob("*.py") if p.is_file())


def test_zero_pipeline_to_template_runtime_imports_or_subprocess_calls():
    """No module in pipeline/ may import from template/ or shell out to template/scripts/."""
    for path in _iter_pipeline_py_files():
        src = path.read_text(encoding="utf-8")
        tree = ast.parse(src, filename=str(path))

        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    assert not alias.name.startswith("template"), (
                        f"{path.name}:{node.lineno} imports {alias.name!r}"
                    )
            elif isinstance(node, ast.ImportFrom):
                mod = node.module or ""
                assert not mod.startswith("template"), (
                    f"{path.name}:{node.lineno} imports from {mod!r}"
                )
            elif isinstance(node, ast.Assign):
                for target in node.targets:
                    if isinstance(target, ast.Name):
                        assert target.id != "TEMPLATE_SCRIPTS", (
                            f"{path.name}:{node.lineno} defines TEMPLATE_SCRIPTS"
                        )

        # Ensure no runtime string literal references template/scripts except qc_local.check_template_qc
        if path.name != "qc_local.py":
            docstring_nodes: set[int] = set()
            for node in ast.walk(tree):
                if isinstance(node, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)):
                    if (
                        node.body
                        and isinstance(node.body[0], ast.Expr)
                        and isinstance(node.body[0].value, ast.Constant)
                        and isinstance(node.body[0].value.value, str)
                    ):
                        docstring_nodes.add(id(node.body[0].value))
            for node in ast.walk(tree):
                if isinstance(node, ast.Constant) and isinstance(node.value, str) and id(node) not in docstring_nodes:
                    assert "template/scripts" not in node.value, (
                        f"{path.name}:{node.lineno} references template/scripts in runtime string"
                    )


def test_zero_sys_path_mutations_in_pipeline_and_thinned_template_runtime():
    """No module in pipeline/ or thinned template runtime files may mutate sys.path."""
    targets = [
        *_iter_pipeline_py_files(),
        TEMPLATE_DIR / "arabic_text.py",
        TEMPLATE_DIR / "brand" / "theme.py",
        TEMPLATE_DIR / "brand" / "three_d.py",
        TEMPLATE_DIR / "src" / "video.py",
        TEMPLATE_DIR / "scripts" / "new_project.py",
        TEMPLATE_DIR / "scripts" / "finalize.py",
        TEMPLATE_DIR / "scripts" / "package_delivery.py",
        TEMPLATE_DIR / "scripts" / "captions.py",
        TEMPLATE_DIR / "scripts" / "align_sentences.py",
        TEMPLATE_DIR / "scripts" / "qc.py",
        TEMPLATE_DIR / "scripts" / "mp4_atoms.py",
    ]
    mutating_methods = {"insert", "append", "remove", "extend", "pop", "clear"}
    for path in targets:
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        for node in ast.walk(tree):
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute):
                val = node.func.value
                if (
                    node.func.attr in mutating_methods
                    and isinstance(val, ast.Attribute)
                    and isinstance(val.value, ast.Name)
                    and val.value.id == "sys"
                    and val.attr == "path"
                ):
                    pytest.fail(f"{path.relative_to(REPO_ROOT)}:{node.lineno} mutates sys.path.{node.func.attr}()")
            if isinstance(node, ast.Assign):
                for tgt in node.targets:
                    if (
                        isinstance(tgt, ast.Subscript)
                        and isinstance(tgt.value, ast.Attribute)
                        and isinstance(tgt.value.value, ast.Name)
                        and tgt.value.value.id == "sys"
                        and tgt.value.attr == "path"
                    ):
                        pytest.fail(f"{path.relative_to(REPO_ROOT)}:{node.lineno} assigns to sys.path[...]")


def test_pipeline_lazy_import_never_eagerly_imports_manim():
    """Importing `pipeline` must stay headless-safe and never eagerly import `manim`."""
    res = subprocess.run(
        [
            sys.executable,
            "-c",
            (
                "import sys, pipeline, pipeline.episode, pipeline.shot_discovery, "
                "pipeline.captions, pipeline.finalize, pipeline.package_delivery, "
                "pipeline.qc_core, pipeline.qc_local; "
                "assert 'manim' not in sys.modules, 'manim was eagerly imported'"
            ),
        ],
        cwd=str(REPO_ROOT),
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )
    assert res.returncode == 0, f"Lazy import check failed: {res.stderr}"


def test_qc_local_runs_root_and_template_tests_in_single_unified_pytest_invocation():
    """evaluate_quality_gate runs tests/ and template/tests/ together without -o pythonpath=..."""
    from pipeline import qc_local

    recorded_cmds: list[list[str]] = []

    def _fake_run(cmd, *, cwd=None, env=None, timeout=None):
        recorded_cmds.append(list(cmd))
        return SimpleNamespace(returncode=0)

    report = qc_local.evaluate_quality_gate(
        env=os.environ.copy(),
        repo_root=REPO_ROOT,
        run_fn=_fake_run,
    )
    breakdown = {c["name"]: c for c in report.get("breakdown", [])}
    assert breakdown["root_pytest"]["ok"] is True
    assert breakdown["template_pytest"]["ok"] is True
    assert len(recorded_cmds) == 1, f"Expected 1 unified pytest call, got {len(recorded_cmds)}"
    cmd = recorded_cmds[0]
    assert "-o" not in cmd
    assert not any("pythonpath=" in arg for arg in cmd)
    assert str(REPO_ROOT / qc_local.TEMPLATE_TEST_SUITE) in cmd
    assert any(arg.endswith("tests/test_wave17a_pipeline_template_decoupling.py") for arg in cmd)


def test_unified_episode_resolver_shot_discovery_and_timeouts():
    """build_video, qc_local, media_selector, and finalize share canonical helpers from pipeline.episode & shot_discovery."""
    from pipeline import (
        audio_master,
        build_video,
        episode,
        finalize,
        media_selector,
        qc_local,
        shot_discovery,
    )

    assert build_video.resolve_episode_dir is episode.resolve_episode_dir
    assert qc_local.resolve_episode_dir is episode.resolve_episode_dir
    assert media_selector.resolve_episode_dir is episode.resolve_episode_dir
    assert build_video.discover_shot_classes is shot_discovery.discover_shot_classes
    assert build_video.clear_shot_ast_cache is shot_discovery.clear_shot_ast_cache

    assert build_video.DEFAULT_FFPROBE_TIMEOUT == episode.DEFAULT_FFPROBE_TIMEOUT == 30
    assert build_video.DEFAULT_FFMPEG_TIMEOUT == episode.DEFAULT_FFMPEG_TIMEOUT == 600
    assert finalize.DEFAULT_FFPROBE_TIMEOUT == episode.DEFAULT_FFPROBE_TIMEOUT
    assert finalize.DEFAULT_FFMPEG_TIMEOUT == episode.DEFAULT_FFMPEG_TIMEOUT
    assert audio_master.DEFAULT_FFPROBE_TIMEOUT == episode.DEFAULT_FFPROBE_TIMEOUT
    assert qc_local.DEFAULT_FFPROBE_TIMEOUT == episode.DEFAULT_FFPROBE_TIMEOUT

    by_name, by_file = shot_discovery.discover_shot_classes(repo_root=REPO_ROOT)
    assert len(by_name) > 0
    assert len(by_file) > 0


def test_canonical_chapter_parser_handles_hh_mm_ss_and_stops_at_section_boundaries():
    """Canonical chapter parser parses MM:SS & HH:MM:SS and stops at ###, ---, and ##."""
    from pipeline.episode import parse_chapters_from_markdown, parse_timestamp_seconds
    from plan import sources_tool

    md = (
        "## فصول الفيديو (YouTube Chapters)\n"
        "- `00:00` البداية\n"
        "- `12:34` الفصل الأوسط\n"
        "- `1:05:10` الفصل الطويل\n"
        "### ملاحظات إضافية\n"
        "- `1:20:00` لا يجب قراءته\n"
        "---\n"
        "- `1:30:00` لا يجب قراءته أيضاً\n"
    )
    chapters = parse_chapters_from_markdown(md)
    assert [c["timestamp"] for c in chapters] == ["00:00", "12:34", "1:05:10"]
    assert [c["start_seconds"] for c in chapters] == [0, 754, 3910]
    assert parse_timestamp_seconds("1:05:10") == 3910

    # plan/sources_tool.py delegates to the same canonical parser
    src_chapters = sources_tool.extract_chapters_from_metadata(md)
    assert [c["timestamp"] for c in src_chapters] == ["00:00", "12:34", "1:05:10"]


def test_thin_template_wrappers_preserve_profiles_and_scaffolder_protections(tmp_path):
    """Thin template wrappers delegate cleanly and preserve 8K60/1080p60 profiles & traversal guards."""
    from pipeline import episode, finalize

    assert "youtube-8k60" in finalize.EXPORT_PROFILES
    assert "facebook-1080p60" in finalize.EXPORT_PROFILES
    assert finalize.EXPORT_PROFILES["youtube-8k60"]["width"] == 7680
    assert finalize.EXPORT_PROFILES["youtube-8k60"]["height"] == 4320
    assert finalize.EXPORT_PROFILES["facebook-1080p60"]["width"] == 1920
    assert finalize.EXPORT_PROFILES["facebook-1080p60"]["height"] == 1080

    # Path traversal and self-overwrite protections remain active
    with pytest.raises(ValueError, match="escapes|traversal"):
        episode.scaffold_project("../escape_dir", base_dir=tmp_path)
    with pytest.raises(ValueError, match="template source directory"):
        episode.scaffold_project(TEMPLATE_DIR / "nested_illegal")

    # Scaffolding into tmp_path creates episode.toml and clean structure
    dest = tmp_path / "ep_wave17a"
    created = episode.scaffold_project(dest, name="ep_wave17a", title="حلقة كوكل الرقمية")
    assert Path(created) == dest.resolve()
    assert (dest / "episode.toml").is_file()
    assert (dest / "Makefile").is_file()

    # Forbidden spelling 'غوغل' is rejected
    with pytest.raises(ValueError, match="كوكل"):
        episode.scaffold_project(tmp_path / "ep_bad_ar", title="خدمات غوغل السحابية")


def test_template_skill_md_has_no_dead_vertical_or_shorts_refs():
    """template/SKILL.md must not reference dead references/vertical.md or vertical Shorts."""
    skill_text = (TEMPLATE_DIR / "SKILL.md").read_text(encoding="utf-8")
    assert "references/vertical.md" not in skill_text
    assert "vertical Shorts" not in skill_text


def test_analytics_cadence_uses_8k60_4320p60_and_passes_validator():
    """dist/analytics_cadence.json uses 8K60 (4320p60, 7680x4320@60) and passes validate_kit."""
    from pipeline.localization_and_publish import validate_kit

    cadence_path = REPO_ROOT / "videos" / "iraq-digital-govt" / "analytics_cadence.json"
    cadence = json.loads(cadence_path.read_text(encoding="utf-8"))
    assert "private_upload_vp9_8k60_checklist" in cadence
    assert "private_upload_vp9_4k60_checklist" not in cadence

    checklist = cadence["private_upload_vp9_8k60_checklist"]
    step_ids = [s["step_id"] for s in checklist["required_steps"]]
    assert "verify_vp09_4320p60" in step_ids
    assert "verify_vp09_2160p60" not in step_ids

    combined_desc = " ".join(s["description"] for s in checklist["required_steps"])
    assert "8K60" in combined_desc
    assert "4320p60" in combined_desc
    assert "7680x4320@60" in combined_desc
    assert "2160p60" not in combined_desc

    kit_report = validate_kit()
    assert kit_report["passed"] is True, f"validate_kit failed: {kit_report['errors']}"


def test_makefile_pyproject_and_readme_wave17a_contracts():
    """Verify root Makefile, pyproject.toml CLI entrypoints, and README.md videos/<SLUG> docs."""
    makefile_text = (REPO_ROOT / "Makefile").read_text(encoding="utf-8")
    assert "EPISODES_DIR ?= videos" in makefile_text
    assert "template/scripts/" not in makefile_text
    assert "pipeline/episode.py" in makefile_text
    assert "pipeline/captions.py" in makefile_text
    assert "-m pytest -v tests/ template/tests/" in makefile_text

    pyproject = tomllib.loads((REPO_ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    scripts = pyproject["project"]["scripts"]
    expected_scripts = {
        "manim-build": "pipeline.build_video:main",
        "manim-qc": "pipeline.qc_local:main",
        "manim-audio": "pipeline.audio_master:main",
        "manim-media": "pipeline.media_selector:main",
        "manim-publish": "pipeline.localization_and_publish:main",
        "manim-thumbnails": "pipeline.thumbnail_gen:main",
        "manim-new-episode": "pipeline.episode:new_episode_main",
    }
    for name, target in expected_scripts.items():
        assert scripts.get(name) == target, f"Missing or mismatched CLI entrypoint {name!r}"

    dev_deps = pyproject["project"]["optional-dependencies"]["dev"]
    assert any(dep.startswith("ruff") for dep in dev_deps)
    assert pyproject["tool"]["pytest"]["ini_options"]["testpaths"] == ["tests", "template/tests"]

    readme_text = (REPO_ROOT / "README.md").read_text(encoding="utf-8")
    assert "videos/<SLUG>" in readme_text
    assert "episodes/<SLUG>" not in readme_text
    assert "cd videos/ep02_cloud_iraq" in readme_text
