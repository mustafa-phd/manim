"""Episode chapter drivers (`Chapter01`..`Chapter14` in `chapters.drivers`) and modular shots (`shots01`..`shots14`).

DAG layer: ``components.*`` -> ``pipeline.*`` -> ``chapters.*`` -> ``pipeline/build_video.py`` / ``pipeline/qc_local.py``.
"""
from __future__ import annotations

CHAPTER_DRIVERS_MODULE: str = "chapters.drivers"

CHAPTER_CLASSES: tuple[str, ...] = (
    "Chapter01",
    "Chapter02",
    "Chapter03",
    "Chapter04",
    "Chapter05",
    "Chapter06",
    "Chapter07",
    "Chapter08",
    "Chapter09",
    "Chapter10",
    "Chapter11",
    "Chapter12",
    "Chapter13",
    "Chapter14",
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

__all__ = ["CHAPTER_CLASSES", "CHAPTER_DRIVERS_MODULE", "CHAPTER_SHOT_MODULES"]
