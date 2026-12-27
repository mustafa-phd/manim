"""Chapter 4 animated — real-media cinematic shots in sequence.

WORD-LEVEL SYNC: every element/motion is triggered by its literal spoken
cue word (build/cues-ch02_04.md). Set scene.cue_times = {(shot_id,
cue_word): absolute_seconds} from ASR word stamps and show() reveals
each element exactly on its word — no lead/lag, chapter total = audio
duration. Without cue_times this renders a silent preview sequence only;
its durations are NOT final timing and must never ship as sync.

helium8-A montage order = narration order (script lines 15-19):
5.6 estimates (S21) -> dinar conversion 5.6bn/1310=4.3m (S21b,
helium10-A, at «الأرجح إن الدينار خطأ وحدة») -> outside
collection (S22) -> social ads (S24)
-> sales not profit (S28) -> the 84 math (S29) -> impossible 840
(S29b, new). The app-tax/who-pays/market/150 shots
(S23/S25/S26/S27) are spoken AFTER the oil/non-oil/customs
comparison, so they montage in Chapter05 after S34/S35 — the 150
no longer precedes its narration.
"""
from components.sync import SyncedChapterScene
import shots04_money as s


class Chapter04(SyncedChapterScene):
    animate_mode = True
    chapter_id = "ch04"
    asr_file = "cues-ch02_04-asr.json"
    SHOTS = (
        s.S21TradeJump, s.S21bDinarConversion,
        s.S22OutsideTax, s.S24SocialAds,
        s.S28SalesNotProfit, s.S29TheMath,
        s.S29bImpossible840,
    )
