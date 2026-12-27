"""Episode chapter scenes (`anim01`..`anim14`) and modular shot definitions (`shots01`..`shots14`).

DAG layer: ``components.*`` -> ``pipeline.*`` -> ``chapters.*`` -> ``pipeline/build_video.py`` / ``pipeline/qc_local.py``.
"""
from __future__ import annotations

CHAPTER_ANIM_MODULES: tuple[str, ...] = (
    "chapters.anim01_opening",
    "chapters.anim02_promises",
    "chapters.anim03_cloud",
    "chapters.anim04_money",
    "chapters.anim05_budget",
    "chapters.anim06_origin",
    "chapters.anim07_boycott",
    "chapters.anim08_structure",
    "chapters.anim09_science",
    "chapters.anim10_obstacles",
    "chapters.anim11_data",
    "chapters.anim12_supporters",
    "chapters.anim13_gtmi",
    "chapters.anim14_tests",
)

CHAPTER_SHOT_MODULES: tuple[str, ...] = (
    "chapters.shots01_opening",
    "chapters.shots02_promises",
    "chapters.shots03_cloud",
    "chapters.shots04_money",
    "chapters.shots05_budget",
    "chapters.shots06_origin",
    "chapters.shots07_boycott",
    "chapters.shots08_structure",
    "chapters.shots09_science",
    "chapters.shots10_obstacles",
    "chapters.shots11_data",
    "chapters.shots12_supporters",
    "chapters.shots13_gtmi",
    "chapters.shots14_tests",
)

__all__ = ["CHAPTER_ANIM_MODULES", "CHAPTER_SHOT_MODULES"]
