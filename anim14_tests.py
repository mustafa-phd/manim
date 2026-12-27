"""Chapter 14 animated in sequence.

Same settled layouts as the stills; cine() reveals each element with its
own in-shot motion (needle/bar sweeps, counts, focus dimming, Ken Burns
plate). Absolute word sync: every step is tied to a literal narration
word in build/cues-ch11_14.md and will be cued at that word's ASR
t_start at the sync stage — provisional holds here, never summed
durations. Direct crossfade transitions, never through empty indigo."""
from components.sync import SyncedChapterScene
import shots14_tests as s


class Chapter14(SyncedChapterScene):
    animate_mode = True
    chapter_id = "ch14"
    asr_file = "cues-ch11_14-asr.json"
    # narration order: S111 S113 S114 S118 S112 S115 S116 S117
    # S117b (100-day requirements, split from S117) S119, then
    # the close in script order — S122 verdict, S123 2015,
    # S121a budget-vote update card at its narrated closing
    # sentence («تحديث: تصويت موازنة ألفين وسبعة وعشرين
    # تأجل للثلاثاء، تسعة وعشرين كانون الأول، ولم يُصوَّت
    # عليها بعد»), S121 return (وبالمتابعة), S121b the
    # verdict («منو يدفع؟ أنت. منو يستفيد؟ لليوم
    # التشكيلات، وتصير أنت بس بتحقق الاختبارات»), then
    # the comments S120, then S124.
    # S120 never precedes S121.
    SHOTS = (
        s.S111ThreeTests, s.S113DraftDeadline, s.S114HundredDayPlan,
        s.S118TransparentAccount, s.S112FeasibilityStudy,
        s.S115DraftMustSettle, s.S116DataAndResearchers,
        s.S117PrepareNotPublish, s.S117bHundredDayRequirements,
        s.S119RealTransaction, s.S122Verdict, s.S123Year2015,
        s.S121aBudgetVotePostponed, s.S121SubscribeReturn,
        s.S121bWhoPaysWhoBenefits, s.S120CommentsQuestion, s.S124EndBridge,
    )
