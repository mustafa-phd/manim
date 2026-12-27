"""Wave 8H regression tests — Chapters 08–14 3D visual upgrade, 2D indicator balance,
realistic 3D hardware phone, evergreen S124EndBridge copy, camera/SFX choreography,
and code health invariants.
"""
from __future__ import annotations

import ast
import importlib
import inspect
import re
from pathlib import Path

import pytest
from manim import Cylinder, Prism, Sphere, Surface, Torus

from pipeline import qc_local
from chapters import shots11_data
from chapters import shots13_gtmi
from chapters import shots14_tests
from pipeline.theme import SMPTE_SAFE_RATIO

ROOT = Path(__file__).resolve().parent.parent

CH08_14_SHOT_FILES = (
    "videos/iraq-digital-govt/chapters/shots08_structure.py",
    "videos/iraq-digital-govt/chapters/shots09_science.py",
    "videos/iraq-digital-govt/chapters/shots10_obstacles.py",
    "videos/iraq-digital-govt/chapters/shots11_data.py",
    "videos/iraq-digital-govt/chapters/shots12_supporters.py",
    "videos/iraq-digital-govt/chapters/shots13_gtmi.py",
    "videos/iraq-digital-govt/chapters/shots14_tests.py",
)

CH08_14_ANIM_MODULES = (
    ("anim08_structure", "Chapter08"),
    ("anim09_science", "Chapter09"),
    ("anim10_obstacles", "Chapter10"),
    ("anim11_data", "Chapter11"),
    ("anim12_supporters", "Chapter12"),
    ("anim13_gtmi", "Chapter13"),
    ("anim14_tests", "Chapter14"),
)

KEEP_EXPORTS = {
    "videos/iraq-digital-govt/chapters/shots11_data.py": {"W", "H", "_transition", "_reveal_text"},
    "videos/iraq-digital-govt/chapters/shots13_gtmi.py": {"hbar", "ring", "waffle", "column"},
}

HEX_RE = re.compile(r"#[0-9A-Fa-f]{6}\b")
THREE_D_PRIMITIVES = (Prism, Sphere, Cylinder, Torus, Surface)


def _count_3d_primitives(scene) -> int:
    count = 0
    for top in getattr(scene, "mobjects", []):
        for mob in top.get_family():
            if isinstance(mob, THREE_D_PRIMITIVES):
                count += 1
    return count


UPGRADED_3D_SHOTS = [
    ("shots08_structure", "S54NotFromZero"),
    ("shots08_structure", "S62NameShrunk"),
    ("shots09_science", "S67Founded2003"),
    ("shots09_science", "S74CourtCase"),
    ("shots10_obstacles", "S80GatewaysUnavailable"),
    ("shots10_obstacles", "S84AiNeedsGround"),
    ("shots10_obstacles", "S85WhoIsResponsible"),
    ("shots10_obstacles", "S86SameSlogan"),
    ("shots11_data", "S89WhoSeesData"),
    ("shots11_data", "S92bDataGovernance"),
    ("shots12_supporters", "S96DedicatedMinistry"),
    ("shots12_supporters", "S99MarketActivation"),
    ("shots12_supporters", "S100CompetitorNotUnifier"),
    ("shots13_gtmi", "S106CoreAndTotal"),
    ("shots13_gtmi", "S109JordanOneEntity"),
    ("shots14_tests", "S114HundredDayPlan"),
    ("shots14_tests", "S119RealTransaction"),
    ("shots14_tests", "S121bWhoPaysWhoBenefits"),
    ("shots14_tests", "S122Verdict"),
    ("shots14_tests", "S123Year2015"),
    ("shots14_tests", "S124EndBridge"),
]


@pytest.mark.parametrize("mod_name,cls_name", UPGRADED_3D_SHOTS)
def test_upgraded_ch08_14_shots_emit_genuine_3d_primitives(mod_name: str, cls_name: str):
    """Every upgraded complex shot across Chapters 08–14 must construct cleanly
    and emit genuine 3D Manim primitives (Prism/Sphere/Cylinder/Torus/Surface)."""
    mod = importlib.import_module(mod_name if "." in mod_name else f"chapters.{mod_name}")
    cls = getattr(mod, cls_name)
    scene = cls()
    scene.construct()
    n3d = _count_3d_primitives(scene)
    assert n3d >= 1, f"{mod_name}.{cls_name} emitted {n3d} 3D primitives (expected >= 1)"


def test_simple_2d_indicator_preserved_in_s102_gtmi_recall():
    """Simple single-value gauge indicator in S102GtmiRecall stays cleanly 2D."""
    src = inspect.getsource(shots13_gtmi.S102GtmiRecall)
    assert "gauge(" in src, "S102GtmiRecall must preserve lightweight 2D gauge()"
    scene = shots13_gtmi.S102GtmiRecall()
    scene.construct()
    assert len(scene.mobjects) >= 2


@pytest.mark.parametrize("cls_name", ["S90OneRoofOneApp", "S91DraftOnly"])
def test_ch11_phones_use_realistic_3d_hardware_phone_obj(cls_name: str):
    """S90OneRoofOneApp and S91DraftOnly must use CH11_PLATES.phone_obj(...)
    instead of crude flat RoundedRectangle phone mockups."""
    cls = getattr(shots11_data, cls_name)
    src = inspect.getsource(cls)
    assert "CH11_PLATES.phone_obj(" in src, f"{cls_name} must use CH11_PLATES.phone_obj(...)"
    assert "_s90_phone_mob" not in src
    scene = cls()
    scene.construct()
    assert len(scene.mobjects) >= 2


def test_s124_end_bridge_evergreen_copy_safe_zones_and_smpte_bounds():
    """S124EndBridge must remove the unproduced January 2027 future-dated promise,
    stay 100% clear of YouTube end-screen safe zones, stay inside SMPTE 80% X bounds,
    and pass qc_local.check_retention_pacing()."""
    src = inspect.getsource(shots14_tests.S124EndBridge.build)
    for forbidden in ("كانون الثاني", "2027", "موعدنا"):
        assert forbidden not in src, f"S124EndBridge still contains future-dated promise token: {forbidden!r}"

    scene = shots14_tests.S124EndBridge()
    _, foreground = scene.build()
    collisions = shots14_tests.check_endscreen_safe_zones(foreground)
    assert collisions == [], f"S124EndBridge overlaps YouTube end-screen safe zones: {collisions}"

    x_limit = 7.111 * SMPTE_SAFE_RATIO
    for mob in foreground:
        assert abs(float(mob.get_left()[0])) <= x_limit + 0.05
        assert abs(float(mob.get_right()[0])) <= x_limit + 0.05

    qc_res = qc_local.check_retention_pacing()
    assert qc_res["ok"] is True, f"qc_local.check_retention_pacing failed: {qc_res}"


@pytest.mark.parametrize("mod_name,cls_name", CH08_14_ANIM_MODULES)
def test_anim08_14_camera_focus_pushes_and_sfx_cues(mod_name: str, cls_name: str):
    """Every anim08..14 driver must configure rich 3D CAMERA_FOCUS_PUSHES
    matching actual chapter SHOTS and schedule >= 4 SFX cues."""
    mod = importlib.import_module(mod_name if "." in mod_name else f"chapters.{mod_name}")
    cls = getattr(mod, cls_name)
    shot_names = {s.__name__ for s in cls.SHOTS}
    pushes = getattr(cls, "CAMERA_FOCUS_PUSHES", {})
    assert len(pushes) >= 4, f"{mod_name}.{cls_name} has only {len(pushes)} CAMERA_FOCUS_PUSHES (expected >= 4)"
    for target in pushes:
        assert target in shot_names, f"{mod_name}.{cls_name} camera push {target!r} not in SHOTS"

    src = Path(ROOT / "videos" / "iraq-digital-govt" / "chapters" / f"{mod_name}.py").read_text(encoding="utf-8")
    assert "camera_focus_push(" in src
    assert src.count("self.cue_sound(") >= 4


@pytest.mark.parametrize("fname", CH08_14_SHOT_FILES)
def test_ch08_14_code_health_no_unused_imports_fadeout_hex_or_dup_wrappers(fname: str):
    """Enforce zero unused imports, zero duplicated plate()/side_plate() wrappers in
    shots11..14, zero FadeOut on Arabic text, zero hardcoded hex literals, and no 10.6 caps."""
    src = (ROOT / fname).read_text(encoding="utf-8")
    tree = ast.parse(src, filename=fname)

    imported = {}
    used = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for a in node.names:
                imported[a.asname or a.name.split(".")[0]] = node.lineno
        elif isinstance(node, ast.ImportFrom):
            for a in node.names:
                if a.name != "*":
                    imported[a.asname or a.name] = node.lineno
        elif isinstance(node, ast.Name) and isinstance(node.ctx, ast.Load):
            used.add(node.id)

    keep = KEEP_EXPORTS.get(fname, set())
    unused = [name for name in imported if name not in used and name not in keep]
    assert unused == [], f"{fname} has unused imports: {unused}"

    if fname in ("videos/iraq-digital-govt/chapters/shots11_data.py", "videos/iraq-digital-govt/chapters/shots12_supporters.py", "videos/iraq-digital-govt/chapters/shots13_gtmi.py", "videos/iraq-digital-govt/chapters/shots14_tests.py"):
        dup_defs = [
            node.name
            for node in tree.body
            if isinstance(node, ast.FunctionDef) and node.name in ("plate", "side_plate")
        ]
        assert dup_defs == [], f"{fname} still defines duplicated wrappers: {dup_defs}"

    assert "FadeOut(" not in src, f"{fname} contains FadeOut("
    assert HEX_RE.findall(src) == [], f"{fname} contains hardcoded hex literals"
    assert "10.6" not in src, f"{fname} contains legacy 10.6 width cap"
