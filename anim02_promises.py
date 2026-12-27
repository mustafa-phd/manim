"""Chapter 2 animated — real-media cinematic shots in sequence.

WORD-LEVEL SYNC: every element/motion is triggered by its literal spoken
cue word (build/cues-ch02_04.md). Set scene.cue_times = {(shot_id,
cue_word): absolute_seconds} from ASR word stamps and show() reveals
each element exactly on its word — no lead/lag, chapter total = audio
duration. Without cue_times this renders a silent preview sequence only;
its durations are NOT final timing and must never ship as sync.
"""
from components.sync import SyncedChapterScene
import shots02_promises as s


class Chapter02(SyncedChapterScene):
    animate_mode = True
    chapter_id = "ch02"
    asr_file = "cues-ch02_04-asr.json"
    SHOTS = (
        s.S09IraqPass, s.S10UrExisting, s.S12Total1048, s.S11Counting,
        s.S13SameName, s.S14UnifyOrRepeat, s.S15ZeroCash, s.S16DigitalDinar,
        s.S17Cash94,
    )
