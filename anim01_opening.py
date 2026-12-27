"""Chapter 1 animated — word-cue synchronisation, not total-duration.

Every visual element/movement is bound to one literal spoken word from
script-working-eval11.txt (full map: build/cues-ch01.md). The scene
exposes two primitives the shots use:

  at(cue_key)   wait until the cue word's start time (absolute sync,
                never summed durations, so rounding cannot drift)
  dur(cue_key)  seconds from that word's start to the next cue word's
                start -- the movement runs inside its own word/phrase
                span and completes as the next word begins

Times come from build/cues-ch01-asr.json when it exists
({cue_key: {"word": ..., "start": s, "end": s}}, produced from ASR
word timestamps of the final narration). Until the voice exists, the
PROVISIONAL times below only time the silent preview; they are not a
timing lock and must never ship as one. Equal total duration alone is
explicitly rejected: sync is per word, element by element.
"""
import json
from pathlib import Path

from manim import Scene

import shots01_opening as s

BUILD = Path(__file__).resolve().parent

# cue_key -> (literal spoken word/phrase in the script, provisional start s)
# Provisional spacing approximates phrase lengths for the silent preview.
WORD_CUES = [
    ("s01.plate", "معاملتك", 0.0),
    ("s01.q", "الثانية", 1.2),
    ("s01.sub", "التطبيقات", 3.0),
    ("s01.out", "تخلصك", 4.6),
    ("s02.plate", "الوزارة", 5.2),
    ("s02.doc", "قرار", 6.4),
    ("s02.hero", "خمسمية وتسعين", 8.0),
    ("s02.out", "بلا قانون", 10.2),
    ("s03.plate", "رسوم", 10.8),
    ("s03.q", "ترفع", 12.0),
    ("s03.lab", "التوصيل", 13.4),
    ("s03.out", "مناصب", 15.2),
    # S04 resolved 2026-12-19: 1520 (unspoken) deleted; hero/unit are
    # the literal opening words. Spoken 1310 lives in S31 at its word.
    ("s04.plate", "فلوسك", 15.8),
    ("s04.hero", "فلوسك", 17.0),
    ("s04.unit", "المحك", 18.6),
    ("s04.out", "الوزارة", 20.0),
    ("s05.plate", "مقياس", 20.6),
    ("s05.iraq.name", "العراق", 21.8),
    # helium10-A: Iraq gauge under half only, exact score and the
    # neighbours burned nowhere early -- dead Saudi/Jordan cues
    # deleted; the needle stops under half on «أقل من النصف».
    ("s05.iraq.value", "أقل من النصف", 23.2),
    ("s05.out", "درجات من مية", 31.4),
    ("s06.plate", "انولدت", 32.0),
    ("s06.clay", "ألواح الطين", 33.2),
    ("s06.now", "الدولة الرقمية", 34.8),
    ("s06.tag", "بلا مصدر رسمي منشور", 35.7),
    ("s06.out", "الحكم", 36.6),
    ("s07.plate", "البرلمان", 37.2),
    ("s07.keep", "الاقتصاد الرقمي والحوكمة", 38.4),
    ("s07.drop1", "والعلوم", 40.2),
    ("s07.drop2", "والتكنولوجيا", 41.6),
    ("s07.q", "بلا", 43.2),
    ("s07.out", "الاسم", 44.8),
    ("s08.plate", "المواطن", 45.4),
    ("s08.citizen", "يفتر", 46.6),
    ("s08.path", "بين ورق ومراجعات", 48.0),
    ("s08.door", "تخلصك من الورق", 50.8),
    ("s08.out", "منو يدفع", 52.6),
]


def load_cue_times():
    """ASR word times if present, else provisional preview times."""
    asr = BUILD / "cues-ch01-asr.json"
    if asr.exists():
        data = json.loads(asr.read_text(encoding="utf-8"))
        return {k: float(v["start"]) for k, v in data.items()}, "asr"
    return {k: t for k, _w, t in WORD_CUES}, "provisional"


class Chapter01(Scene):
    animate_mode = True
    opening_mode = True

    def construct(self):
        self.cue_times, self.cue_source = load_cue_times()
        self._ordered = sorted(self.cue_times.items(), key=lambda kv: kv[1])
        print(f"[cues] source={self.cue_source} cues={len(self.cue_times)}")
        for cls in (s.S01Hook, s.S02NoLaw, s.S03Pocket, s.S04Dollar,
                    s.S05Gtmi, s.S06Title, s.S07NameShrink, s.S08PaperMaze):
            self.build = lambda cls=cls: cls.build(self)
            cls.construct(self)

    def at(self, cue_key):
        """Sync to the cue word's absolute start; no-op if already past
        (a late cue is reported, never silently absorbed)."""
        target = self.cue_times[cue_key]
        now = self.time
        if target > now:
            self.wait(target - now)
        elif now - target > 1 / 30:
            print(f"[cues] LATE {cue_key} by {now - target:.3f}s")

    def dur(self, cue_key, cap=None):
        """Span from this cue word to the next cue word (its own span)."""
        start = self.cue_times[cue_key]
        nxt = [t for _k, t in self._ordered if t > start]
        span = (nxt[0] - start) if nxt else 1.2
        return min(span, cap) if cap else span
