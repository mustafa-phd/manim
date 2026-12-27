"""Chapter 7 animated, radical rebuild 2026-12-19.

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

import shots07_boycott as s

BUILD = Path(__file__).resolve().parent

# cue_key -> (literal spoken word in script-working-eval11.txt, provisional s)
WORD_CUES = [
    ("s45.question", "أعلنت", 0.70),
    ("s45.huquq", "حقوق", 1.85),
    ("s45.ishraqa", "وإشراقة", 3.00),
    ("s45.abshir", "وأبشر", 4.15),
    ("s45.badr", "بدر", 5.30),
    ("s45.independents", "ومستقلين", 6.45),
    ("s46.table", "اعتراض", 10.00),
    ("s46.hero", "خمسة", 12.65),
    ("s46.reasons", "الحكومة", 13.80),
    ("s47.seats", "حضر", 17.50),
    ("s47.present", "ميتين", 18.65),
    ("s47.total", "تلثمية", 19.80),
    ("s47.absent", "ثمانية", 20.95),
    ("s48.declared", "ثمنطعش", 24.00),
    ("s48.q", "فما", 25.15),
    ("s48.absent", "الغايبين", 26.30),
    ("s49.door", "لباب", 29.85),
    ("s49.door_lab", "محاصصة", 31.00),
    ("s49.posts", "المناصب", 33.30),
    ("s49.wanted", "تقلل", 34.45),
    ("s50.who", "هيام", 38.00),
    ("s50.trunk", "وحذّرت", 39.15),
    ("s50.branches", "الهيكل", 40.30),
    ("s50.dept", "خمسة", 41.45),
    ("s50.leaves", "وعشرات", 42.60),
    ("s50.section", "خمسة", 43.75),
    # S51 (helium2): spoken order, units apart.
    ("s51.departments", "خمسة", 47.30),
    ("s51.dozens", "وعشرات", 48.45),
    ("s51.over75", "وبعض", 49.60),
    ("s51.unit", "وحدة", 50.75),
    ("s52.question", "واستشهدت", 56.60),
    ("s52.cited", "تسعمية", 57.75),
    ("s52.published", "خمسمية", 58.90),
    ("s52.clash", "بينما", 60.05),
    # S52b (helium14-A): montage after S52, before S53; cue
    # words are line 39's literal words (تلثمية/ستمية/تشمل/
    # أربعة), provisional times shifted accordingly below.
    ("s52b.start300", "تلثمية", 61.20),
    ("s52b.to600", "ستمية", 62.35),
    ("s52b.question", "تشمل", 63.50),
    ("s52b.staff4000", "أربعة", 64.65),
    ("s53.building", "قسم", 68.20),
    ("s53.roof", "شعبة", 69.35),
    ("s53.crane", "مناصب", 70.50),
    ("s53.late", "منين", 71.65),
    # Spoken order: S53 posts, S53E 15 vs 19 Dec (line 41),
    # S53B tax 10, S53F celebrity ad fees (line 43), S53C, S53D.
    ("s53e.discussed", "بخمسطعش", 72.80),
    ("s53e.statement", "بيان", 73.95),
    ("s53e.reports", "تقارير", 75.10),
    ("s53e.two", "روايتان", 76.25),
    ("s53e.update", "تأجل", 77.40),
    ("s53b.draft", "موازنة", 78.55),
    ("s53b.ten", "عشرة", 79.70),
    ("s53b.scope", "الهاتف", 80.85),
    ("s53b.description", "وصفها", 82.00),
    ("s53b.draft_note", "الرسمي", 83.15),
    ("s53f.attrib", "المرسومي", 86.70),
    ("s53f.fees", "رسوم", 87.85),
    ("s53f.creators", "وصناع", 89.00),
    ("s53f.norate", "بلا", 90.15),
    ("s53c.article", "تسعطعش", 93.70),
    ("s53c.attrib", "استعراض", 94.25),
    ("s53c.who", "الوزراء", 94.85),
    ("s53c.retain", "والاحتفاظ", 96.00),
    ("s53c.eighty", "بثمانين", 97.15),
    ("s53c.includes", "تشمل", 98.30),
    ("s53d.twenty", "عشرين", 101.85),
    ("s53d.cancelled", "ألغى", 103.00),
    ("s53d.ten", "العشرة", 104.15),
    ("s53d.basis", "أساس", 105.30),
]


def load_cue_times():
    asr = BUILD / "cues-ch05_07-asr.json"
    if asr.exists():
        data = json.loads(asr.read_text(encoding="utf-8"))
        return {k: float(v["start"]) for k, v in data.items()}, "asr"
    return {k: t for k, _w, t in WORD_CUES}, "provisional"


class Chapter07(Scene):
    animate_mode = True

    def construct(self):
        self.cue_times, self.cue_source = load_cue_times()
        self._ordered = sorted(self.cue_times.items(), key=lambda kv: kv[1])
        print(f"[cues] source={self.cue_source} cues={len(self.cue_times)}")
        for cls in (s.S45BoycottBlocs, s.S46WhyBoycott, s.S47Attendance261, s.S48BoycottersVsAbsent, s.S49QuotaFear, s.S50YasiriWarning, s.S51SecondFormula, s.S52Number950vs590, s.S52bStaff300to600, s.S53PostsBeforeBudget, s.S53ETwoBudgetDates, s.S53BBudgetTax10, s.S53FCelebrityAdFees, s.S53CArticle19Retain80, s.S53DTax20CancelledVs10):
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
