"""Chapter 10 animated — word-cue forced-alignment synchronisation.

Every beat is bound to a literal spoken word from `video/script-round36.txt`
(lines 59–71: mobile transaction disconnect, three obstacles, electronic then
paper, Stripe/PayPal unavailable, two-layer payment fees, local/small/alt
gateways, E-Commerce System No. 4, dispute mechanism, AI power/cooling, and
leadership overlap).
"""
from pathlib import Path

from components.sync import SyncedChapterScene
import shots10_obstacles as s

BUILD = Path(__file__).resolve().parent

# (cue_key, literal spoken word in video/script-round36.txt, provisional s)
WORD_CUES = [
    ("s77.disconnect", "وينقطع الاتصال", 0.0),
    ("s78.obstacles", "اتصال المواطن", 3.2),
    ("s79.paper", "تعال راجع بالورق", 6.4),
    ("s80.gateways", "سترايب وباي بال", 9.8),
    ("s81.two_layers", "بطبقتين", 13.0),
    ("s81.areeba", "عمولة أريبا", 14.8),
    ("s81b.sale_100k", "بيع مية ألف", 18.0),
    ("s81c.plan_limits", "حدّه الأدنى", 21.4),
    ("s81c.third_plan", "وبخطة ثالثة", 23.2),
    ("s81d.local", "ثانياً، المحلي", 26.4),
    ("s81d2.small", "ثالثاً، العملية الصغيرة", 29.8),
    ("s81e.alternatives", "رابعاً، البدائل", 33.2),
    ("s82.system4", "نظام التجارة الإلكترونية", 36.6),
    ("s83.dispute", "بنزاع الدفع", 40.0),
    ("s84.ai_ground", "والكهرباء والتبريد", 43.4),
    ("s85.who_leads", "منو يقود المنظومة", 46.8),
    ("s86.sovereignty", "السيادة الرقمية", 50.2),
]


class Chapter10(SyncedChapterScene):
    animate_mode = True
    chapter_id = "ch10"
    asr_file = "cues-ch08_10-asr.json"
    word_cues = WORD_CUES
    build_dir = BUILD
    SHOTS = (
        s.S77AppBreaksDayOne, s.S78ThreeObstacles, s.S79ElectronicThenPaper,
        s.S80GatewaysUnavailable, s.S81CommissionCap, s.S81bSaleEffect,
        s.S81cPlanLimits, s.S81dLocal, s.S81d2Small, s.S81eAlternatives,
        s.S82EcommerceSystem, s.S83NoDisputeMechanism, s.S84AiNeedsGround,
        s.S85WhoIsResponsible, s.S86SameSlogan,
    )


load_cue_times = Chapter10.load_cues
