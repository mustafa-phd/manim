"""Chapter 6 animated, radical rebuild 2026-12-19.

Word-cue synchronisation, not total-duration: every element/movement is
bound to one literal spoken word (build/cues-ch05_07.md). at(cue) syncs
to the cue word's absolute ASR start; dur(cue) spans to the next cue
word. Times come from build/cues-ch05_07-asr.json when it exists
({cue_key: {"word": ..., "start": s, "end": s}} from forced alignment
of the final narration); until the voice exists the PROVISIONAL times
below only time the silent preview and must never ship as a lock.
"""
import json
from pathlib import Path

from manim import Scene

import shots06_origin as s

BUILD = Path(__file__).resolve().parent

# cue_key -> (literal spoken word in script-working-eval11.txt, provisional s)
WORD_CUES = [
    ("s37.road", "أول", 0.70),
    ("s37.apr", "سنة", 1.85),
    ("s37.sep", "لأيلول", 3.00),
    ("s37.jun", "بحزيران", 4.15),
    ("s37.oct", "بيوم", 5.30),
    # S38 (helium2): advisership strip runs from Nov 2022; the
    # discussion start is derived, overlap is 4-5 months.
    ("s38.adviser", "كمستشار", 8.85),
    ("s38.idea", "بدايتها", 10.00),
    ("s38.overlap", "تداخلت", 11.15),
    ("s38.badge", "أربعة", 12.30),
    # S39 (helium2): June feasibility and the reported 133 pages
    # are two separate documents, in spoken order.
    ("s39.feasibility", "بحزيران", 15.85),
    ("s39.hero", "مية", 17.00),
    ("s39.reported", "بلا", 18.15),
    ("s39.two", "وثيقتين", 19.30),
    # S40 (helium2): al-Darraji first, allocation claim second.
    ("s40.darraji", "الدراجي", 25.15),
    ("s40.right_words", "يگول", 26.30),
    ("s40.left_words", "الحقيبة", 28.60),
    ("s40.vs", "الولادة", 29.75),
    ("s41.thread_r", "والروايتان", 33.30),
    ("s41.right", "أحد", 34.45),
    ("s41.thread_l", "الثانية", 35.60),
    ("s41.left", "الحقيبة", 36.75),
    ("s41.knot", "مشروع", 37.90),
    ("s41.verdict", "مشروع", 39.05),
    ("s42.rows", "بيوم", 42.60),
    ("s42.hands", "التصويت", 43.75),
    ("s42.box", "البرلمان", 44.90),
    ("s42.ballot", "التصويت", 46.05),
    ("s42.check", "نالوا", 47.20),
    ("s42.vote", "بيوم", 48.35),
    ("s42.minister", "محمد", 49.50),
    ("s43.crane", "ومنو", 53.05),
    ("s43.masters", "ماجستير", 54.20),
    ("s43.reconstruction", "للإعمار", 55.35),
    ("s43.industry", "للصناعة", 56.50),
    ("s43.name", "يقودها", 57.65),
    ("s44.belt", "ورأس", 61.20),
    ("s44.military", "التصنيع", 62.35),
    ("s44.adviser", "مستشار", 63.50),
    ("s44.digital", "تكفي", 64.65),
]


def load_cue_times():
    asr = BUILD / "cues-ch05_07-asr.json"
    if asr.exists():
        data = json.loads(asr.read_text(encoding="utf-8"))
        return {k: float(v["start"]) for k, v in data.items()}, "asr"
    return {k: t for k, _w, t in WORD_CUES}, "provisional"


class Chapter06(Scene):
    animate_mode = True

    def construct(self):
        self.cue_times, self.cue_source = load_cue_times()
        self._ordered = sorted(self.cue_times.items(), key=lambda kv: kv[1])
        print(f"[cues] source={self.cue_source} cues={len(self.cue_times)}")
        for cls in (s.S37Timeline, s.S38Overlap, s.S39Study133, s.S40TwoStories, s.S41BothExplain, s.S42VoteFirstMinister, s.S43CvMinistries, s.S44CvVerdict):
            cls.construct(self)

    def at(self, cue_key):
        target = self.cue_times[cue_key]
        now = self.time
        if target > now:
            self.wait(target - now)
        elif now - target > 1 / 30:
            print(f"[cues] LATE {cue_key} by {now - target:.3f}s")

    def dur(self, cue_key, cap=None):
        start = self.cue_times[cue_key]
        nxt = [t for _k, t in self._ordered if t > start]
        span = (nxt[0] - start) if nxt else 1.2
        return min(span, cap) if cap else span
