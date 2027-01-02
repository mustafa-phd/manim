"""Canonical frozen episode statistics and Arabic figure labels (Round 36).

Single source of truth shared across chapter shots, bilingual captions
(`videos/iraq-digital-govt/captions/`), and 4K thumbnails (`pipeline/thumbnail_gen.py`),
eliminating factual drift against `videos/iraq-digital-govt/metadata_seo.md`
and `videos/iraq-digital-govt/script-round36.txt`.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, fields as _dataclass_fields


@dataclass(frozen=True)
class EpisodeFacts:
    """Immutable canonical episode figures for the Iraq Digital Economy episode."""

    # E-commerce annual sales volume (USD billions) — Al-Masalah / Minister statement (23 Nov 2026)
    ecommerce_sales_billions: float = 5.6
    ecommerce_sales_ar: str = "5.6 مليار"
    ecommerce_sales_ar_full: str = "5.6 مليار دولار"

    # Theoretical corporate profit tax range (15% tax on 10%-20% net margin, USD millions)
    profit_tax_low_millions: int = 84
    profit_tax_high_millions: int = 168
    profit_tax_range_ar: str = "84–168 مليون"
    profit_tax_low_ar: str = "84 مليون"

    # Impossible tax ceiling if 15% were levied on 100% of gross sales (USD millions)
    impossible_tax_ceiling_millions: int = 840

    # Currency issued outside banks (Central Bank of Iraq, Sep 2026)
    cash_outside_banks_percent: int = 94
    cash_outside_banks_ar: str = "94%"

    # Additional canonical benchmarks referenced across chapters & metadata
    corporate_tax_rate_percent: int = 15
    oil_revenue_share_percent: int = 88
    gtmi_iraq_score: float = 46.42
    gtmi_saudi_score: float = 99.64
    gtmi_saudi_score_ar: str = "99.64"
    gtmi_jordan_score: float = 91.40
    gtmi_jordan_score_ar: str = "91.40"
    gtmi_scale_label_ar: str = "من 100 · 197 اقتصاداً"
    gtmi_saudi_group_label_ar: str = "السعودية · الفئة A"
    gtmi_jordan_group_label_ar: str = "الأردن · الفئة A"
    gtmi_iraq_group_label_ar: str = "العراق · الفئة C"

    # Jordan's former & current ministry names (used strictly for Jordan in S109JordanOneEntity)
    jordan_former_ministry_name_ar: str = "وزارة الاتصالات وتكنولوجيا المعلومات"
    jordan_current_ministry_name_ar: str = "وزارة الاقتصاد الرقمي والريادة"

    # Mudher Mohammed Salih & Mustafa Sanad canonical official titles
    mudher_salih_title_ar: str = "المستشار المالي لرئيس الوزراء"
    mustafa_sanad_title_ar: str = "وزير الاتصالات مصطفى سند"

    # Hedged tax basis comparison strip (script-round36.txt:L45)
    tax_basis_hedged_strip_ar: str = "أساس الحساب ممكن يختلف بين النسبتين"

    # Data Governance committee & approved framework (Dec 17, 2026)
    data_governance_committee_ar: str = "اللجنة العليا للتحول الرقمي والذكاء الاصطناعي"
    data_governance_framework_ar: str = "الإطار الوطني لحوكمة البيانات"

    # Al-Darraji technical advisor tenure (Nov 2022 – Sep 2025)
    aldarraji_advisor_end_year: int = 2025
    aldarraji_advisor_tenure_ar: str = "2022–2025"

    # Customs revenue (2025, canonical script: 2.4–2.6T IQD, > $1.8B)
    customs_revenue_iqd_low_trillions: float = 2.4
    customs_revenue_iqd_high_trillions: float = 2.6
    customs_revenue_usd_floor_billions: float = 1.8

    # Central Bank of Iraq (CBI) official USD/IQD selling rates
    cbi_official_rate_iqd: int = 1510
    cbi_official_rate_ar: str = "1,510"
    cbi_official_rate_2025_iqd: int = 1310
    cbi_official_rate_2025_ar: str = "1,310"

    # Nov 2026 dinar unit-error conversion: 5.6B IQD ÷ 1,510 IQD/USD ≈ $3.7M
    dinar_conversion_usd_millions: float = 3.7
    dinar_conversion_usd_ar: str = "3.7"

    # Non-oil actual revenue (2025 fiscal year only: 14.977T IQD / 1,310 IQD/USD = $11.43B)
    non_oil_revenue_iqd_trillions: float = 14.977
    non_oil_revenue_usd_billions: float = 11.43

    # Category B caveated figures (Round 36)
    research_authority_staff_approx: int = 4000
    research_authority_staff_ar: str = "حوالي 4,000"
    research_authority_staff_en: str = "~4,000"
    research_authority_staff_caveat_ar: str = "بلا جدول ملاك منشور"
    research_authority_staff_2015_approx: int = 11000
    research_authority_staff_2015_ar: str = "11,000"

    draft_law_deadline_caveat_ar: str = "بلا مصدر منشور"
    merged_entities_caveat_ar: str = "قرار غير منشور"

    yasiri_departments_min_ar: str = "25 قسماً على الأقل"
    yasiri_secondary_source_caveat_ar: str = "مصدر ثانوي غير موثق رسمياً"

    budget_2027_article19_title_ar: str = "المادة 19 — مسودة موازنة 2027"
    budget_2027_cabinet_session_date_ar: str = "29 كانون الأول 2026"
    budget_2027_unvoted_short_ar: str = "مسودة لم تُصوَّت بعد"

    canonical_ministry_name_ar: str = "وزارة الاقتصاد الرقمي"

    # Ministry staffing targets & reported efficiency savings
    ministry_staff_start_target: int = 300
    ministry_staff_start_ar: str = "300"
    ministry_staff_growth_target: int = 600
    ministry_staff_growth_ar: str = "600"
    reported_savings_millions: int = 150
    reported_savings_ar: str = "150 مليون دولار"
    reported_savings_short_ar: str = "150 مليون"

    # Official decision references (Cabinet Decision 590 vs cited 950)
    cabinet_decision_ar: str = "590"
    cited_decision_ar: str = "950"

    # Canonical chapter-level figures bound across all 14 shot modules
    ndc_launch_ar: str = "آب 2023"
    feasibility_study_pages_ar: str = "133 صفحة"
    merged_entities_count: int = 5
    merged_entities_count_ar: str = "5"
    ministry_fields_count: int = 7
    ministry_fields_count_ar: str = "7"
    science_merger_year_ar: str = "2015"
    science_no_law_years_ar: str = "9 سنين"
    qi_local_commission_pct: str = "1%"
    qi_intl_commission_low_pct: str = "2%"
    qi_intl_commission_high_pct: str = "2.75%"
    qi_txn_cap_iqd_ar: str = "50,000 د.ع"
    qi_small_ticket_threshold_ar: str = "5,000 د.ع"
    data_center_outage_target_pct: str = "0%"
    esign_law_gap_years_ar: str = "13 سنة"
    esign_law_span_ar: str = "2012 – 2025"
    hundred_day_plan_ar: str = "100 يوم"
    hundred_day_plan_announced_date_ar: str = "18 تشرين الثاني 2026"
    hundred_day_plan_announced_label_ar: str = "إعلان الخطة"

    # Audited shot-level canonical claims, dates, issuers, group names, and Category B caveats
    profit_tax_margin_scenario_label_ar: str = "ضريبة سيناريو الهامش"
    profit_tax_margin_scenario_full_ar: str = "ضريبة سيناريو الهامش: 84 إلى 168 مليون دولار"
    study_start_approx_date_ar: str = "أيار 2025 (تقديراً)"
    parliament_vote_date_ar: str = "15 تشرين الأول 2026"
    ministry_group_money_services_ar: str = "فلوس وخدمات"
    ministry_group_tech_ar: str = "تقنية"
    ministry_group_protection_ar: str = "حماية"
    directorate_standalone_option_ar: str = "كل مجال دائرة وحدها؟"
    directorate_merged_option_ar: str = "لو مدموج ويا غيره؟"
    directorate_structure_caveat_ar: str = "بلا هيكل رسمي منشور"
    dispute_mechanism_caveat_ar: str = "آلية مو منشورة بوضوح"
    dispute_protection_hedged_ar: str = "حماية مو منشورة بوضوح"
    esign_instructions_issuer_ar: str = "صدرت عن وزارة الاتصالات وحدها"
    esign_instructions_date_ar: str = "19 أيار 2025"
    esign_instructions_number_ar: str = "رقم 1 لسنة 2025"
    jordan_trc_caveat_ar: str = "مع هيئة تنظيم اتصالات مستقلة"
    verdict_no_law_ar: str = "بلا قانون خاص"
    verdict_no_announced_cost_ar: str = "بلا كلفة معلنة"
    verdict_no_settled_authority_ar: str = "بلا صلاحيات محسومة"


EPISODE_FACTS: EpisodeFacts = EpisodeFacts()

# Pre-Round-36 stale figures strictly forbidden across chapters, captions, and thumbnails
STALE_FIGURES_FORBIDDEN: tuple[str, ...] = (
    "5.5 مليار",
    "82.5 مليون",
    "5.5B",
    "82.5M",
    "٥ مليارات",
    "٨٢ مليون",
)


def find_stale_figures(text: str) -> list[str]:
    """Return any forbidden stale pre-round-36 figure strings detected in `text`."""
    raw = str(text or "")
    return [tok for tok in STALE_FIGURES_FORBIDDEN if tok in raw]


VERIFIED_EPISODE_PCT_ALLOWLIST: frozenset[str] = frozenset(
    {
        "0%", "0.5%", "1%", "2%", "2.75%", "6%", "10%", "15%", "20%", "21%",
        "43.6%", "56.4%", "79%", "80%", "88%", "94%", "100%",
    }
)
FORBIDDEN_GTMI_PCT_RE = re.compile(r"\b(?:46\.42?|99\.64|91\.40?)\s*[%٪]")


def find_gtmi_pct_violations(text: str) -> list[str]:
    """Return any GTMI 0-100 index scores erroneously labeled with a percent sign in `text`."""
    return [m.group(0) for m in FORBIDDEN_GTMI_PCT_RE.finditer(str(text or ""))]


# Programmatic uppercase constant exports (omitting intentionally pruned legacy aliases)
_PRUNED_EXPORTS = frozenset({
    "ALDARRAJI_ADVISOR_END_YEAR",
    "CASH_OUTSIDE_BANKS_AR",
    "ECOMMERCE_SALES_AR_FULL",
    "PROFIT_TAX_LOW_AR",
})
_GENERATED_EXPORTS: list[str] = []
for _f in _dataclass_fields(EpisodeFacts):
    _sym = _f.name.upper()
    if _sym not in _PRUNED_EXPORTS:
        globals()[_sym] = getattr(EPISODE_FACTS, _f.name)
        _GENERATED_EXPORTS.append(_sym)

__all__ = sorted(
    {
        "EPISODE_FACTS",
        "EpisodeFacts",
        "FORBIDDEN_GTMI_PCT_RE",
        "STALE_FIGURES_FORBIDDEN",
        "VERIFIED_EPISODE_PCT_ALLOWLIST",
        "find_gtmi_pct_violations",
        "find_stale_figures",
        *_GENERATED_EXPORTS,
    }
)
