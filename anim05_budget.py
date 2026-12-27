"""Chapter 5 animated, radical rebuild 2026-12-19.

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

import shots04_money as s4
import shots05_budget as s

BUILD = Path(__file__).resolve().parent

# cue_key -> (literal spoken word in script-working-eval11.txt, provisional s)
WORD_CUES = [
    ("s31.sheet", "بسعر", 0.0),
    ("s31.label", "للمصارف", 1.85),
    ("s31.hero", "ألف", 3.00),
    ("s31.unit", "للدولار", 4.15),
    ("s32.ring", "قارنوا", 10.00),
    ("s32.arc", "غطى", 11.15),
    ("s32.centre", "ثمانية", 12.30),
    ("s32.other_arc", "وغير", 13.45),
    ("s32.leader", "النفطية", 14.60),
    ("s32.other", "النفطية", 15.75),
    ("s32.drop", "الإيرادات", 16.90),
    ("s33.year", "بألفين", 20.45),
    ("s33.hero", "خمسطعش", 21.60),
    ("s33.approx", "أحدعش", 22.75),
    ("s33.customs", "والكمارك", 23.90),
    # S33b (helium8-A new): 84 < half an oil day (228/day), spoken
    # between the non-oil total and customs (script line 21).
    ("s33b.day", "ميتين", 25.05),
    ("s33b.tax", "فالأربعة", 27.30),
    ("s33b.half", "نص", 29.55),
    ("s34.cables", "والكمارك", 32.00),
    ("s34.box", "وحدها", 33.15),
    ("s34.hero", "وتريليونين", 34.30),
    ("s34.approx", "أكثر", 35.45),
    ("s34.quay_gold", "فإذا", 36.60),
    ("s34.quay_rest", "المقصود", 37.75),
    # S35 (heliumB dec26-E): the new script never adds 84+150;
    # each stands alone: «نقارن كل واحد وحده: التوفير… مية وخمسين…
    # وضريبة… أربعة وثمانين… وكل واحد وحده بعيد هواي عن كمارك
    # ألفين وخمسة وعشرين، فوگ مليار وثمانمية مليون دولار».
    # helium8-A: S23/S25/S26/S27 montage HERE, after customs, at
    # their spoken place (script lines 23-25); the 150 (S27) no
    # longer precedes the oil/non-oil/customs comparison. String
    # keys "S27:مية" are read by shots02 show().
    ("S23:فرض", "فرض", 39.50),
    ("S23:ضرائب", "ضرائب", 40.80),
    ("S23:رسوم", "رسوم", 42.10),
    ("S23:بقانون", "بقانون", 43.40),
    ("S25:انفرض", "انفرض", 45.50),
    ("S25:طلب", "طلب", 46.80),
    ("S25:تنتقل", "تنتقل", 48.10),
    ("S25:المواطن", "المواطن", 49.40),
    ("S26:بائع", "بائع", 51.50),
    ("S26:ياخذ", "ياخذ", 52.80),
    ("S26:دفع", "دفع", 54.10),
    ("S26:الاستلام", "الاستلام", 55.40),
    ("S27:مية", "مية", 57.50),
    ("S27:وخمسين", "وخمسين", 58.80),
    ("S27:مليون", "مليون", 60.10),
    ("S27:توفير", "توفير", 61.40),
    ("s35.title", "نقارن", 63.50),
    ("s35.saving", "التوفير", 64.65),
    ("s35.tax", "وضريبة", 65.80),
    ("s35.baseline", "بعيد", 66.95),
    ("s35.tower", "كمارك", 68.10),
    ("s35.tower_lab", "فوگ", 69.25),
    # helium10-A: S30 deleted -- after S35 it repeated the same
    # spoken comparison (84/150 each alone, far from customs);
    # S35 carries that line, S36 follows it directly.
    # S36 (helium2): one sentence alone, spoken order.
    ("s36.promise", "خلصنا", 70.80),
    ("s36.useful", "ممكن", 71.95),
    ("s36.second", "للثانية", 73.10),
    ("s36.narrow", "بالتعريف", 74.25),
]


def load_cue_times():
    asr = BUILD / "cues-ch05_07-asr.json"
    if asr.exists():
        data = json.loads(asr.read_text(encoding="utf-8"))
        return {k: float(v["start"]) for k, v in data.items()}, "asr"
    return {k: t for k, _w, t in WORD_CUES}, "provisional"


class Chapter05(Scene):
    animate_mode = True

    def construct(self):
        self.cue_times, self.cue_source = load_cue_times()
        self._ordered = sorted(self.cue_times.items(), key=lambda kv: kv[1])
        print(f"[cues] source={self.cue_source} cues={len(self.cue_times)}")
        # helium8-A narration order: price -> oil -> non-oil ->
        # half-oil-day (S33b) -> customs -> app tax/who pays/market
        # -> 150 (S27) -> comparison (S35) -> conclusion
        # (S30 deleted helium10-A: duplicate of S35).
        # S23/S25/S26/S27 classes live in
        # shots04_money; they montage here at their spoken words.
        for cls in (s.S31Accounts2025, s.S32OilShare, s.S33NonOilTotal,
                    s.S33bHalfOilDay, s.S34CustomsAlone,
                    s4.S23AppTaxLaw, s4.S25WhoPays, s4.S26MarketReality,
                    s4.S27SavingClaim, s.S35FarFromSecond,
                    s.S36WhyMinistry):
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
