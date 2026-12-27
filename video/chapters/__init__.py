"""Episode chapter scenes (`anim01`..`anim14`) and modular shot definitions (`shots01`..`shots14`).

DAG layer: ``components.*`` -> ``pipeline.*`` -> ``chapters.*`` -> ``build_video.py`` / ``qc_local.py``.
"""
from __future__ import annotations

CHAPTER_ANIM_MODULES: tuple[str, ...] = (
    "video.chapters.anim01_opening",
    "video.chapters.anim02_promises",
    "video.chapters.anim03_cloud",
    "video.chapters.anim04_money",
    "video.chapters.anim05_budget",
    "video.chapters.anim06_origin",
    "video.chapters.anim07_boycott",
    "video.chapters.anim08_structure",
    "video.chapters.anim09_science",
    "video.chapters.anim10_obstacles",
    "video.chapters.anim11_data",
    "video.chapters.anim12_supporters",
    "video.chapters.anim13_gtmi",
    "video.chapters.anim14_tests",
)

CHAPTER_SHOT_MODULES: tuple[str, ...] = (
    "video.chapters.shots01_opening",
    "video.chapters.shots02_promises",
    "video.chapters.shots03_cloud",
    "video.chapters.shots04_money",
    "video.chapters.shots05_budget",
    "video.chapters.shots06_origin",
    "video.chapters.shots07_boycott",
    "video.chapters.shots08_structure",
    "video.chapters.shots09_science",
    "video.chapters.shots10_obstacles",
    "video.chapters.shots11_data",
    "video.chapters.shots12_supporters",
    "video.chapters.shots13_gtmi",
    "video.chapters.shots14_tests",
)

__all__ = ["CHAPTER_ANIM_MODULES", "CHAPTER_SHOT_MODULES"]
