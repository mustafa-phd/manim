"""Canonical frozen episode statistics and Arabic figure labels (Round 36).

Single source of truth shared across chapter shots, bilingual captions
(`videos/iraq-digital-govt/captions/`), and 4K thumbnails (`pipeline/thumbnail_gen.py`),
eliminating factual drift against `videos/iraq-digital-govt/metadata_seo.md`
and `videos/iraq-digital-govt/script-round36.txt`.
"""
from __future__ import annotations

from dataclasses import dataclass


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
    profit_tax_high_ar: str = "168 مليون"

    # Impossible tax ceiling if 15% were levied on 100% of gross sales (USD millions)
    impossible_tax_ceiling_millions: int = 840
    impossible_tax_ceiling_ar: str = "840 مليون"

    # Currency issued outside banks (Central Bank of Iraq, Sep 2026)
    cash_outside_banks_percent: int = 94
    cash_outside_banks_fraction: float = 0.94
    cash_outside_banks_ar: str = "94%"
    cash_outside_banks_indic_ar: str = "٩٤٪"

    # Additional canonical benchmarks referenced across chapters & metadata
    corporate_tax_rate_percent: int = 15
    oil_revenue_share_percent: int = 88
    gtmi_iraq_score: float = 46.42
    # GTMI neighbor scores (World Bank GTMI — matching S108SaudiJordan & script-round36.txt)
    gtmi_saudi_score: float = 99.64
    gtmi_saudi_score_ar: str = "99.64"
    gtmi_jordan_score: float = 91.40
    gtmi_jordan_score_ar: str = "91.40"
    gtmi_economies_count_ar: str = "197 اقتصاداً"
    gtmi_scale_label_ar: str = "من 100 · 197 اقتصاداً"

    # Jordan's former & current ministry names (used strictly for Jordan in S109JordanOneEntity)
    jordan_former_ministry_name_ar: str = "وزارة الاتصالات وتكنولوجيا المعلومات"
    jordan_current_ministry_name_ar: str = "وزارة الاقتصاد الرقمي والريادة"

    # Mudher Mohammed Salih canonical official title
    mudher_salih_title_ar: str = "المستشار المالي لرئيس الوزراء"

    # Hedged tax basis comparison strip (script-round36.txt:L45)
    tax_basis_hedged_strip_ar: str = "أساس الحساب ممكن يختلف بين النسبتين"

    # Data Governance committee & approved framework (Dec 17, 2026)
    data_governance_committee_ar: str = "اللجنة العليا للتحول الرقمي والذكاء الاصطناعي"
    data_governance_framework_ar: str = "الإطار الوطني لحوكمة البيانات"

    # Al-Darraji technical advisor tenure (Nov 2022 – Sep 2025)
    aldarraji_advisor_start_year: int = 2022
    aldarraji_advisor_end_year: int = 2025
    aldarraji_advisor_tenure_ar: str = "2022–2025"
    aldarraji_advisor_tenure_full_ar: str = "تشرين الثاني 2022 – أيلول 2025"
    # Customs revenue (2025, canonical script: 2.4–2.6T IQD, > $1.8B)
    customs_revenue_iqd_low_trillions: float = 2.4
    customs_revenue_iqd_high_trillions: float = 2.6
    customs_revenue_iqd_range_ar: str = "2.4–2.6 تريليون"
    customs_revenue_usd_floor_billions: float = 1.8
    customs_revenue_usd_floor_ar: str = "1.8 مليار دولار"

    # Central Bank of Iraq (CBI) official USD/IQD selling rate to banks (`cbi.iq`, effective Oct 7, 2026)
    # Buy 1,500 / Official Sell to banks 1,510 / Sell 2 1,520 IQD/USD
    cbi_official_rate_iqd: int = 1510
    cbi_official_rate_ar: str = "1,510"

    # Historical 2025 fiscal-year CBI official selling rate to banks (2025-only, through early Oct 2026)
    # Used strictly for 2025 historical fiscal-year actuals (109T IQD oil, 14.977T IQD non-oil, 2.4–2.6T IQD customs)
    cbi_official_rate_2025_iqd: int = 1310
    cbi_official_rate_2025_ar: str = "1,310"

    # Nov 2026 dinar unit-error conversion: 5.6B IQD ÷ 1,510 IQD/USD = $3,708,609.27 ≈ $3.7M
    dinar_conversion_usd_millions: float = 3.7
    dinar_conversion_usd_ar: str = "3.7"
    dinar_conversion_usd_full_ar: str = "3.7 مليون دولار"

    # Non-oil actual revenue (2025 fiscal year only: 14.977T IQD / 1,310 IQD/USD = $11.43B)
    non_oil_revenue_iqd_trillions: float = 14.977
    non_oil_revenue_iqd_ar: str = "14.977 تريليون دينار"
    non_oil_revenue_usd_billions: float = 11.43
    non_oil_revenue_usd_ar: str = "11.43 مليار دولار"
    non_oil_revenue_usd_en: str = "$11.43B"

    # Category B caveated figures (Round 36 — never render bare uncaveated staff/savings literals)
    # Research Authority staff (`round36-item-148`: ~4,000 staff & researchers, no published staffing table)
    research_authority_staff_approx: int = 4000
    research_authority_staff_ar: str = "حوالي 4,000"
    research_authority_staff_caveat_ar: str = "بلا جدول ملاك منشور"
    research_authority_staff_full_ar: str = "حوالي 4,000 (بلا جدول ملاك منشور)"
    research_authority_staff_en: str = "~4,000"
    research_authority_staff_2015_approx: int = 11000
    research_authority_staff_2015_ar: str = "11,000"

    # Draft law 3-month promise (`round36-item-143`: no published primary source)
    draft_law_deadline_caveat_ar: str = "بلا مصدر منشور"
    draft_law_deadline_full_ar: str = "أجل 3 أشهر (غير ملزم — بلا مصدر منشور)"

    # Cabinet Decision 590 / merged entities (`round36-item-146`: unpublished cabinet decision text)
    merged_entities_caveat_ar: str = "قرار غير منشور"
    merged_entities_full_ar: str = "5 جهات منقولة (قرار غير منشور)"

    # Feasibility study 133 pages (`round36-item-147`: unverified attributed claim)
    feasibility_study_caveat_ar: str = "ادعاء منقول بلا وثيقة منشورة"
    feasibility_study_pages_caveated_ar: str = "133 صفحة (بلا وثيقة منشورة)"

    # Yasiri staffing/structure warning (`round36-item-144`: Category B secondary-source estimate)
    yasiri_departments_min: int = 25
    yasiri_departments_min_ar: str = "25 قسماً على الأقل"
    yasiri_secondary_source_caveat_ar: str = "مصدر ثانوي غير موثق رسمياً"
    yasiri_departments_caveated_ar: str = "25 قسماً على الأقل (مصدر ثانوي)"

    # 2027 draft budget Article 19 & Dec 29, 2026 Cabinet session date-qualified status
    budget_2027_draft_label_ar: str = "مسودة موازنة 2027"
    budget_2027_article19_title_ar: str = "المادة 19 — مسودة موازنة 2027"
    budget_2027_cabinet_session_date_ar: str = "29 كانون الأول 2026"
    budget_2027_cabinet_session_status_ar: str = "تأجل التصويت للثلاثاء 29 كانون الأول 2026 — لم تُصوَّت بعد حتى ذلك التاريخ"
    budget_2027_cabinet_session_status_en: str = "Postponed to Tue Dec 29, 2026 — unvoted as of Dec 29, 2026"
    budget_2027_unvoted_short_ar: str = "مسودة لم تُصوَّت بعد"

    # Historical parliamentary citation vs canonical active ministry name
    parliament_quoted_ministry_name_ar: str = "الاقتصاد الرقمي والحوكمة والعلوم والتكنولوجيا"
    canonical_ministry_name_ar: str = "وزارة الاقتصاد الرقمي"

    # Ministry staffing targets (announced start ~300, undated target ~600)
    ministry_staff_start_target: int = 300
    ministry_staff_start_ar: str = "300"
    ministry_staff_growth_target: int = 600
    ministry_staff_growth_ar: str = "600"

    # Reported efficiency savings ($150M claim, not direct new treasury revenue)
    reported_savings_millions: int = 150
    reported_savings_ar: str = "150 مليون دولار"
    reported_savings_short_ar: str = "150 مليون"

    # Official decision references (Cabinet Decision 590 vs cited 950)
    cabinet_decision_number: int = 590
    cabinet_decision_ar: str = "590"
    cited_decision_number: int = 950
    cited_decision_ar: str = "950"

    # Canonical chapter-level figures bound across all 14 shot modules
    ndc_launch_ar: str = "آب 2023"
    feasibility_study_pages: int = 133
    feasibility_study_pages_ar: str = "133 صفحة"
    merged_entities_count: int = 5
    merged_entities_count_ar: str = "5"
    ministry_fields_count: int = 7
    ministry_fields_count_ar: str = "7"
    science_merger_year: int = 2015
    science_merger_year_ar: str = "2015"
    science_no_law_years: int = 9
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
    study_start_approx_label_ar: str = "بداية غير موثقة"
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

# Exported canonical constants for direct import
ECOMMERCE_SALES_BILLIONS: float = EPISODE_FACTS.ecommerce_sales_billions
ECOMMERCE_SALES_AR: str = EPISODE_FACTS.ecommerce_sales_ar
ECOMMERCE_SALES_AR_FULL: str = EPISODE_FACTS.ecommerce_sales_ar_full

PROFIT_TAX_LOW_MILLIONS: int = EPISODE_FACTS.profit_tax_low_millions
PROFIT_TAX_HIGH_MILLIONS: int = EPISODE_FACTS.profit_tax_high_millions
PROFIT_TAX_RANGE_AR: str = EPISODE_FACTS.profit_tax_range_ar
PROFIT_TAX_LOW_AR: str = EPISODE_FACTS.profit_tax_low_ar
PROFIT_TAX_HIGH_AR: str = EPISODE_FACTS.profit_tax_high_ar

IMPOSSIBLE_TAX_CEILING_MILLIONS: int = EPISODE_FACTS.impossible_tax_ceiling_millions
IMPOSSIBLE_TAX_CEILING_AR: str = EPISODE_FACTS.impossible_tax_ceiling_ar

CASH_OUTSIDE_BANKS_PERCENT: int = EPISODE_FACTS.cash_outside_banks_percent
CASH_OUTSIDE_BANKS_FRACTION: float = EPISODE_FACTS.cash_outside_banks_fraction
CASH_OUTSIDE_BANKS_AR: str = EPISODE_FACTS.cash_outside_banks_ar
CASH_OUTSIDE_BANKS_INDIC_AR: str = EPISODE_FACTS.cash_outside_banks_indic_ar

CORPORATE_TAX_RATE_PERCENT: int = EPISODE_FACTS.corporate_tax_rate_percent
OIL_REVENUE_SHARE_PERCENT: int = EPISODE_FACTS.oil_revenue_share_percent
GTMI_IRAQ_SCORE: float = EPISODE_FACTS.gtmi_iraq_score
GTMI_SAUDI_SCORE: float = EPISODE_FACTS.gtmi_saudi_score
GTMI_SAUDI_SCORE_AR: str = EPISODE_FACTS.gtmi_saudi_score_ar
GTMI_JORDAN_SCORE: float = EPISODE_FACTS.gtmi_jordan_score
GTMI_JORDAN_SCORE_AR: str = EPISODE_FACTS.gtmi_jordan_score_ar
GTMI_ECONOMIES_COUNT_AR: str = EPISODE_FACTS.gtmi_economies_count_ar
GTMI_SCALE_LABEL_AR: str = EPISODE_FACTS.gtmi_scale_label_ar
JORDAN_FORMER_MINISTRY_NAME_AR: str = EPISODE_FACTS.jordan_former_ministry_name_ar
JORDAN_CURRENT_MINISTRY_NAME_AR: str = EPISODE_FACTS.jordan_current_ministry_name_ar
MUDHER_SALIH_TITLE_AR: str = EPISODE_FACTS.mudher_salih_title_ar
TAX_BASIS_HEDGED_STRIP_AR: str = EPISODE_FACTS.tax_basis_hedged_strip_ar
DATA_GOVERNANCE_COMMITTEE_AR: str = EPISODE_FACTS.data_governance_committee_ar
DATA_GOVERNANCE_FRAMEWORK_AR: str = EPISODE_FACTS.data_governance_framework_ar
ALDARRAJI_ADVISOR_START_YEAR: int = EPISODE_FACTS.aldarraji_advisor_start_year
ALDARRAJI_ADVISOR_END_YEAR: int = EPISODE_FACTS.aldarraji_advisor_end_year
ALDARRAJI_ADVISOR_TENURE_AR: str = EPISODE_FACTS.aldarraji_advisor_tenure_ar
ALDARRAJI_ADVISOR_TENURE_FULL_AR: str = EPISODE_FACTS.aldarraji_advisor_tenure_full_ar
CUSTOMS_REVENUE_IQD_LOW_TRILLIONS: float = EPISODE_FACTS.customs_revenue_iqd_low_trillions
CUSTOMS_REVENUE_IQD_HIGH_TRILLIONS: float = EPISODE_FACTS.customs_revenue_iqd_high_trillions
CUSTOMS_REVENUE_IQD_RANGE_AR: str = EPISODE_FACTS.customs_revenue_iqd_range_ar
CUSTOMS_REVENUE_USD_FLOOR_BILLIONS: float = EPISODE_FACTS.customs_revenue_usd_floor_billions
CUSTOMS_REVENUE_USD_FLOOR_AR: str = EPISODE_FACTS.customs_revenue_usd_floor_ar

CBI_OFFICIAL_RATE_IQD: int = EPISODE_FACTS.cbi_official_rate_iqd
CBI_OFFICIAL_RATE_AR: str = EPISODE_FACTS.cbi_official_rate_ar
CBI_OFFICIAL_RATE_2025_IQD: int = EPISODE_FACTS.cbi_official_rate_2025_iqd
CBI_OFFICIAL_RATE_2025_AR: str = EPISODE_FACTS.cbi_official_rate_2025_ar
DINAR_CONVERSION_USD_MILLIONS: float = EPISODE_FACTS.dinar_conversion_usd_millions
DINAR_CONVERSION_USD_AR: str = EPISODE_FACTS.dinar_conversion_usd_ar
DINAR_CONVERSION_USD_FULL_AR: str = EPISODE_FACTS.dinar_conversion_usd_full_ar

NON_OIL_REVENUE_IQD_TRILLIONS: float = EPISODE_FACTS.non_oil_revenue_iqd_trillions
NON_OIL_REVENUE_IQD_AR: str = EPISODE_FACTS.non_oil_revenue_iqd_ar
NON_OIL_REVENUE_USD_BILLIONS: float = EPISODE_FACTS.non_oil_revenue_usd_billions
NON_OIL_REVENUE_USD_AR: str = EPISODE_FACTS.non_oil_revenue_usd_ar
NON_OIL_REVENUE_USD_EN: str = EPISODE_FACTS.non_oil_revenue_usd_en

RESEARCH_AUTHORITY_STAFF_APPROX: int = EPISODE_FACTS.research_authority_staff_approx
RESEARCH_AUTHORITY_STAFF_AR: str = EPISODE_FACTS.research_authority_staff_ar
RESEARCH_AUTHORITY_STAFF_CAVEAT_AR: str = EPISODE_FACTS.research_authority_staff_caveat_ar
RESEARCH_AUTHORITY_STAFF_FULL_AR: str = EPISODE_FACTS.research_authority_staff_full_ar
RESEARCH_AUTHORITY_STAFF_EN: str = EPISODE_FACTS.research_authority_staff_en
RESEARCH_AUTHORITY_STAFF_2015_APPROX: int = EPISODE_FACTS.research_authority_staff_2015_approx
RESEARCH_AUTHORITY_STAFF_2015_AR: str = EPISODE_FACTS.research_authority_staff_2015_ar

DRAFT_LAW_DEADLINE_CAVEAT_AR: str = EPISODE_FACTS.draft_law_deadline_caveat_ar
DRAFT_LAW_DEADLINE_FULL_AR: str = EPISODE_FACTS.draft_law_deadline_full_ar
MERGED_ENTITIES_CAVEAT_AR: str = EPISODE_FACTS.merged_entities_caveat_ar
MERGED_ENTITIES_FULL_AR: str = EPISODE_FACTS.merged_entities_full_ar
FEASIBILITY_STUDY_CAVEAT_AR: str = EPISODE_FACTS.feasibility_study_caveat_ar
FEASIBILITY_STUDY_PAGES_CAVEATED_AR: str = EPISODE_FACTS.feasibility_study_pages_caveated_ar

YASIRI_DEPARTMENTS_MIN: int = EPISODE_FACTS.yasiri_departments_min
YASIRI_DEPARTMENTS_MIN_AR: str = EPISODE_FACTS.yasiri_departments_min_ar
YASIRI_SECONDARY_SOURCE_CAVEAT_AR: str = EPISODE_FACTS.yasiri_secondary_source_caveat_ar
YASIRI_DEPARTMENTS_CAVEATED_AR: str = EPISODE_FACTS.yasiri_departments_caveated_ar

BUDGET_2027_DRAFT_LABEL_AR: str = EPISODE_FACTS.budget_2027_draft_label_ar
BUDGET_2027_ARTICLE19_TITLE_AR: str = EPISODE_FACTS.budget_2027_article19_title_ar
BUDGET_2027_CABINET_SESSION_DATE_AR: str = EPISODE_FACTS.budget_2027_cabinet_session_date_ar
BUDGET_2027_CABINET_SESSION_STATUS_AR: str = EPISODE_FACTS.budget_2027_cabinet_session_status_ar
BUDGET_2027_CABINET_SESSION_STATUS_EN: str = EPISODE_FACTS.budget_2027_cabinet_session_status_en
BUDGET_2027_UNVOTED_SHORT_AR: str = EPISODE_FACTS.budget_2027_unvoted_short_ar

PARLIAMENT_QUOTED_MINISTRY_NAME_AR: str = EPISODE_FACTS.parliament_quoted_ministry_name_ar
CANONICAL_MINISTRY_NAME_AR: str = EPISODE_FACTS.canonical_ministry_name_ar

MINISTRY_STAFF_START_TARGET: int = EPISODE_FACTS.ministry_staff_start_target
MINISTRY_STAFF_START_AR: str = EPISODE_FACTS.ministry_staff_start_ar
MINISTRY_STAFF_GROWTH_TARGET: int = EPISODE_FACTS.ministry_staff_growth_target
MINISTRY_STAFF_GROWTH_AR: str = EPISODE_FACTS.ministry_staff_growth_ar

REPORTED_SAVINGS_MILLIONS: int = EPISODE_FACTS.reported_savings_millions
REPORTED_SAVINGS_AR: str = EPISODE_FACTS.reported_savings_ar
REPORTED_SAVINGS_SHORT_AR: str = EPISODE_FACTS.reported_savings_short_ar

CABINET_DECISION_NUMBER: int = EPISODE_FACTS.cabinet_decision_number
CABINET_DECISION_AR: str = EPISODE_FACTS.cabinet_decision_ar
CITED_DECISION_NUMBER: int = EPISODE_FACTS.cited_decision_number
CITED_DECISION_AR: str = EPISODE_FACTS.cited_decision_ar

NDC_LAUNCH_AR: str = EPISODE_FACTS.ndc_launch_ar
FEASIBILITY_STUDY_PAGES: int = EPISODE_FACTS.feasibility_study_pages
FEASIBILITY_STUDY_PAGES_AR: str = EPISODE_FACTS.feasibility_study_pages_ar
MERGED_ENTITIES_COUNT: int = EPISODE_FACTS.merged_entities_count
MERGED_ENTITIES_COUNT_AR: str = EPISODE_FACTS.merged_entities_count_ar
MINISTRY_FIELDS_COUNT: int = EPISODE_FACTS.ministry_fields_count
MINISTRY_FIELDS_COUNT_AR: str = EPISODE_FACTS.ministry_fields_count_ar
SCIENCE_MERGER_YEAR: int = EPISODE_FACTS.science_merger_year
SCIENCE_MERGER_YEAR_AR: str = EPISODE_FACTS.science_merger_year_ar
SCIENCE_NO_LAW_YEARS: int = EPISODE_FACTS.science_no_law_years
SCIENCE_NO_LAW_YEARS_AR: str = EPISODE_FACTS.science_no_law_years_ar
QI_LOCAL_COMMISSION_PCT: str = EPISODE_FACTS.qi_local_commission_pct
QI_INTL_COMMISSION_LOW_PCT: str = EPISODE_FACTS.qi_intl_commission_low_pct
QI_INTL_COMMISSION_HIGH_PCT: str = EPISODE_FACTS.qi_intl_commission_high_pct
QI_TXN_CAP_IQD_AR: str = EPISODE_FACTS.qi_txn_cap_iqd_ar
QI_SMALL_TICKET_THRESHOLD_AR: str = EPISODE_FACTS.qi_small_ticket_threshold_ar
DATA_CENTER_OUTAGE_TARGET_PCT: str = EPISODE_FACTS.data_center_outage_target_pct
ESIGN_LAW_GAP_YEARS_AR: str = EPISODE_FACTS.esign_law_gap_years_ar
ESIGN_LAW_SPAN_AR: str = EPISODE_FACTS.esign_law_span_ar
HUNDRED_DAY_PLAN_AR: str = EPISODE_FACTS.hundred_day_plan_ar
HUNDRED_DAY_PLAN_ANNOUNCED_DATE_AR: str = EPISODE_FACTS.hundred_day_plan_announced_date_ar
HUNDRED_DAY_PLAN_ANNOUNCED_LABEL_AR: str = EPISODE_FACTS.hundred_day_plan_announced_label_ar

PROFIT_TAX_MARGIN_SCENARIO_LABEL_AR: str = EPISODE_FACTS.profit_tax_margin_scenario_label_ar
PROFIT_TAX_MARGIN_SCENARIO_FULL_AR: str = EPISODE_FACTS.profit_tax_margin_scenario_full_ar
STUDY_START_APPROX_DATE_AR: str = EPISODE_FACTS.study_start_approx_date_ar
STUDY_START_APPROX_LABEL_AR: str = EPISODE_FACTS.study_start_approx_label_ar
PARLIAMENT_VOTE_DATE_AR: str = EPISODE_FACTS.parliament_vote_date_ar
MINISTRY_GROUP_MONEY_SERVICES_AR: str = EPISODE_FACTS.ministry_group_money_services_ar
MINISTRY_GROUP_TECH_AR: str = EPISODE_FACTS.ministry_group_tech_ar
MINISTRY_GROUP_PROTECTION_AR: str = EPISODE_FACTS.ministry_group_protection_ar
DIRECTORATE_STANDALONE_OPTION_AR: str = EPISODE_FACTS.directorate_standalone_option_ar
DIRECTORATE_MERGED_OPTION_AR: str = EPISODE_FACTS.directorate_merged_option_ar
DIRECTORATE_STRUCTURE_CAVEAT_AR: str = EPISODE_FACTS.directorate_structure_caveat_ar
DISPUTE_MECHANISM_CAVEAT_AR: str = EPISODE_FACTS.dispute_mechanism_caveat_ar
DISPUTE_PROTECTION_HEDGED_AR: str = EPISODE_FACTS.dispute_protection_hedged_ar
ESIGN_INSTRUCTIONS_ISSUER_AR: str = EPISODE_FACTS.esign_instructions_issuer_ar
ESIGN_INSTRUCTIONS_DATE_AR: str = EPISODE_FACTS.esign_instructions_date_ar
ESIGN_INSTRUCTIONS_NUMBER_AR: str = EPISODE_FACTS.esign_instructions_number_ar
JORDAN_TRC_CAVEAT_AR: str = EPISODE_FACTS.jordan_trc_caveat_ar
VERDICT_NO_LAW_AR: str = EPISODE_FACTS.verdict_no_law_ar
VERDICT_NO_ANNOUNCED_COST_AR: str = EPISODE_FACTS.verdict_no_announced_cost_ar
VERDICT_NO_SETTLED_AUTHORITY_AR: str = EPISODE_FACTS.verdict_no_settled_authority_ar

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


__all__ = [
    "ALDARRAJI_ADVISOR_END_YEAR",
    "ALDARRAJI_ADVISOR_START_YEAR",
    "ALDARRAJI_ADVISOR_TENURE_AR",
    "ALDARRAJI_ADVISOR_TENURE_FULL_AR",
    "BUDGET_2027_ARTICLE19_TITLE_AR",
    "BUDGET_2027_CABINET_SESSION_DATE_AR",
    "BUDGET_2027_CABINET_SESSION_STATUS_AR",
    "BUDGET_2027_CABINET_SESSION_STATUS_EN",
    "BUDGET_2027_DRAFT_LABEL_AR",
    "BUDGET_2027_UNVOTED_SHORT_AR",
    "CABINET_DECISION_AR",
    "CABINET_DECISION_NUMBER",
    "CANONICAL_MINISTRY_NAME_AR",
    "CASH_OUTSIDE_BANKS_AR",
    "CASH_OUTSIDE_BANKS_FRACTION",
    "CASH_OUTSIDE_BANKS_INDIC_AR",
    "CASH_OUTSIDE_BANKS_PERCENT",
    "CBI_OFFICIAL_RATE_2025_AR",
    "CBI_OFFICIAL_RATE_2025_IQD",
    "CBI_OFFICIAL_RATE_AR",
    "CBI_OFFICIAL_RATE_IQD",
    "CITED_DECISION_AR",
    "CITED_DECISION_NUMBER",
    "CORPORATE_TAX_RATE_PERCENT",
    "CUSTOMS_REVENUE_IQD_HIGH_TRILLIONS",
    "CUSTOMS_REVENUE_IQD_LOW_TRILLIONS",
    "CUSTOMS_REVENUE_IQD_RANGE_AR",
    "CUSTOMS_REVENUE_USD_FLOOR_AR",
    "CUSTOMS_REVENUE_USD_FLOOR_BILLIONS",
    "DATA_CENTER_OUTAGE_TARGET_PCT",
    "DATA_GOVERNANCE_COMMITTEE_AR",
    "DATA_GOVERNANCE_FRAMEWORK_AR",
    "DINAR_CONVERSION_USD_AR",
    "DINAR_CONVERSION_USD_FULL_AR",
    "DINAR_CONVERSION_USD_MILLIONS",
    "DIRECTORATE_MERGED_OPTION_AR",
    "DIRECTORATE_STANDALONE_OPTION_AR",
    "DIRECTORATE_STRUCTURE_CAVEAT_AR",
    "DISPUTE_MECHANISM_CAVEAT_AR",
    "DISPUTE_PROTECTION_HEDGED_AR",
    "DRAFT_LAW_DEADLINE_CAVEAT_AR",
    "DRAFT_LAW_DEADLINE_FULL_AR",
    "ECOMMERCE_SALES_AR",
    "ECOMMERCE_SALES_AR_FULL",
    "ECOMMERCE_SALES_BILLIONS",
    "EPISODE_FACTS",
    "ESIGN_INSTRUCTIONS_DATE_AR",
    "ESIGN_INSTRUCTIONS_ISSUER_AR",
    "ESIGN_INSTRUCTIONS_NUMBER_AR",
    "ESIGN_LAW_GAP_YEARS_AR",
    "ESIGN_LAW_SPAN_AR",
    "EpisodeFacts",
    "FEASIBILITY_STUDY_CAVEAT_AR",
    "FEASIBILITY_STUDY_PAGES",
    "FEASIBILITY_STUDY_PAGES_AR",
    "FEASIBILITY_STUDY_PAGES_CAVEATED_AR",
    "GTMI_ECONOMIES_COUNT_AR",
    "GTMI_IRAQ_SCORE",
    "GTMI_JORDAN_SCORE",
    "GTMI_JORDAN_SCORE_AR",
    "GTMI_SAUDI_SCORE",
    "GTMI_SAUDI_SCORE_AR",
    "GTMI_SCALE_LABEL_AR",
    "HUNDRED_DAY_PLAN_ANNOUNCED_DATE_AR",
    "HUNDRED_DAY_PLAN_ANNOUNCED_LABEL_AR",
    "HUNDRED_DAY_PLAN_AR",
    "IMPOSSIBLE_TAX_CEILING_AR",
    "IMPOSSIBLE_TAX_CEILING_MILLIONS",
    "JORDAN_CURRENT_MINISTRY_NAME_AR",
    "JORDAN_FORMER_MINISTRY_NAME_AR",
    "JORDAN_TRC_CAVEAT_AR",
    "MERGED_ENTITIES_CAVEAT_AR",
    "MERGED_ENTITIES_COUNT",
    "MERGED_ENTITIES_COUNT_AR",
    "MERGED_ENTITIES_FULL_AR",
    "MINISTRY_FIELDS_COUNT",
    "MINISTRY_FIELDS_COUNT_AR",
    "MINISTRY_GROUP_MONEY_SERVICES_AR",
    "MINISTRY_GROUP_PROTECTION_AR",
    "MINISTRY_GROUP_TECH_AR",
    "MINISTRY_STAFF_GROWTH_AR",
    "MINISTRY_STAFF_GROWTH_TARGET",
    "MINISTRY_STAFF_START_AR",
    "MINISTRY_STAFF_START_TARGET",
    "MUDHER_SALIH_TITLE_AR",
    "NDC_LAUNCH_AR",
    "NON_OIL_REVENUE_IQD_AR",
    "NON_OIL_REVENUE_IQD_TRILLIONS",
    "NON_OIL_REVENUE_USD_AR",
    "NON_OIL_REVENUE_USD_BILLIONS",
    "NON_OIL_REVENUE_USD_EN",
    "OIL_REVENUE_SHARE_PERCENT",
    "PARLIAMENT_QUOTED_MINISTRY_NAME_AR",
    "PARLIAMENT_VOTE_DATE_AR",
    "PROFIT_TAX_HIGH_AR",
    "PROFIT_TAX_HIGH_MILLIONS",
    "PROFIT_TAX_LOW_AR",
    "PROFIT_TAX_LOW_MILLIONS",
    "PROFIT_TAX_MARGIN_SCENARIO_FULL_AR",
    "PROFIT_TAX_MARGIN_SCENARIO_LABEL_AR",
    "PROFIT_TAX_RANGE_AR",
    "QI_INTL_COMMISSION_HIGH_PCT",
    "QI_INTL_COMMISSION_LOW_PCT",
    "QI_LOCAL_COMMISSION_PCT",
    "QI_SMALL_TICKET_THRESHOLD_AR",
    "QI_TXN_CAP_IQD_AR",
    "REPORTED_SAVINGS_AR",
    "REPORTED_SAVINGS_MILLIONS",
    "REPORTED_SAVINGS_SHORT_AR",
    "RESEARCH_AUTHORITY_STAFF_2015_APPROX",
    "RESEARCH_AUTHORITY_STAFF_2015_AR",
    "RESEARCH_AUTHORITY_STAFF_APPROX",
    "RESEARCH_AUTHORITY_STAFF_AR",
    "RESEARCH_AUTHORITY_STAFF_CAVEAT_AR",
    "RESEARCH_AUTHORITY_STAFF_EN",
    "RESEARCH_AUTHORITY_STAFF_FULL_AR",
    "SCIENCE_MERGER_YEAR",
    "SCIENCE_MERGER_YEAR_AR",
    "SCIENCE_NO_LAW_YEARS",
    "SCIENCE_NO_LAW_YEARS_AR",
    "STALE_FIGURES_FORBIDDEN",
    "STUDY_START_APPROX_DATE_AR",
    "STUDY_START_APPROX_LABEL_AR",
    "TAX_BASIS_HEDGED_STRIP_AR",
    "VERDICT_NO_ANNOUNCED_COST_AR",
    "VERDICT_NO_LAW_AR",
    "VERDICT_NO_SETTLED_AUTHORITY_AR",
    "YASIRI_DEPARTMENTS_CAVEATED_AR",
    "YASIRI_DEPARTMENTS_MIN",
    "YASIRI_DEPARTMENTS_MIN_AR",
    "YASIRI_SECONDARY_SOURCE_CAVEAT_AR",
    "find_stale_figures",
]
