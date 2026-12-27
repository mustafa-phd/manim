"""Chapter 11 animated in sequence.

Same settled layouts as the stills; cine() reveals each element with its
own in-shot motion (needle/bar sweeps, counts, focus dimming, Ken Burns
plate). Absolute word sync: every step is tied to a literal narration
word in build/cues-ch11_14.md and will be cued at that word's ASR
t_start at the sync stage — provisional holds here, never summed
durations. Direct crossfade transitions, never through empty indigo."""
from components.sync import SyncedChapterScene
import shots11_data as s


class Chapter11(SyncedChapterScene):
    animate_mode = True
    chapter_id = "ch11"
    asr_file = "cues-ch11_14-asr.json"
    # narration order: S87 S90 S88 S92b S91 S92 S89 (helium9-D:
    # the 17 Dec committee/document beat sits before the
    # no-law / no-regulator / no-date beats it introduces)
    SHOTS = (
        s.S87SensitiveTransfer, s.S90OneRoofOneApp, s.S88FearNotTransfer,
        s.S92bDataGovernance, s.S91DraftOnly, s.S92NoDate, s.S89WhoSeesData,
    )
