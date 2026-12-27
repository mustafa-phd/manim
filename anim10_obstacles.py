"""Chapter 10 animated (S77-S86; helium13-A fee group is six
shots: S81CommissionCap معادلة الطبقتين, S81bSaleEffect أثر
بيع 100,000, S81c حدود/خطة ثالثة, S81dLocal ثانياً المحلي
وحده, S81d2Small ثالثاً الصغيرة وحدها, S81eAlternatives
بدائل+شروط انضمام), real-media language.

In-shot motion lives in shots10_obstacles (phone shake, node pulses,
looping path, broken-path cross, fee bars, document zoom, clash,
?-lines, mirror payoff, Ken Burns); transitions crossfade directly. Absolute word-level sync: every element/motion is bound
to a literal trigger word in build/cues-ch08_10.md and fires at that
word's ASR start time when the voice exists; provisional holds here
are NOT the final timing.
"""
from components.sync import SyncedChapterScene
import shots10_obstacles as s


class Chapter10(SyncedChapterScene):
    animate_mode = True
    chapter_id = "ch10"
    asr_file = "cues-ch08_10-asr.json"
    SHOTS = (
        s.S77AppBreaksDayOne, s.S78ThreeObstacles, s.S79ElectronicThenPaper,
        s.S80GatewaysUnavailable, s.S81CommissionCap, s.S81bSaleEffect,
        s.S81cPlanLimits, s.S81dLocal, s.S81d2Small, s.S81eAlternatives,
        s.S82EcommerceSystem, s.S83NoDisputeMechanism, s.S84AiNeedsGround,
        s.S85WhoIsResponsible, s.S86SameSlogan,
    )
