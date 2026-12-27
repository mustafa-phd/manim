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
    # Customs revenue (2025, canonical script: 2.4–2.6T IQD, > $1.8B)
    customs_revenue_iqd_low_trillions: float = 2.4
    customs_revenue_iqd_high_trillions: float = 2.6
    customs_revenue_iqd_range_ar: str = "2.4–2.6 تريليون"
    customs_revenue_usd_floor_billions: float = 1.8
    customs_revenue_usd_floor_ar: str = "1.8 مليار دولار"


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
CUSTOMS_REVENUE_IQD_LOW_TRILLIONS: float = EPISODE_FACTS.customs_revenue_iqd_low_trillions
CUSTOMS_REVENUE_IQD_HIGH_TRILLIONS: float = EPISODE_FACTS.customs_revenue_iqd_high_trillions
CUSTOMS_REVENUE_IQD_RANGE_AR: str = EPISODE_FACTS.customs_revenue_iqd_range_ar
CUSTOMS_REVENUE_USD_FLOOR_BILLIONS: float = EPISODE_FACTS.customs_revenue_usd_floor_billions
CUSTOMS_REVENUE_USD_FLOOR_AR: str = EPISODE_FACTS.customs_revenue_usd_floor_ar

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
    "CASH_OUTSIDE_BANKS_AR",
    "CASH_OUTSIDE_BANKS_FRACTION",
    "CASH_OUTSIDE_BANKS_INDIC_AR",
    "CASH_OUTSIDE_BANKS_PERCENT",
    "CORPORATE_TAX_RATE_PERCENT",
    "CUSTOMS_REVENUE_IQD_HIGH_TRILLIONS",
    "CUSTOMS_REVENUE_IQD_LOW_TRILLIONS",
    "CUSTOMS_REVENUE_IQD_RANGE_AR",
    "CUSTOMS_REVENUE_USD_FLOOR_AR",
    "CUSTOMS_REVENUE_USD_FLOOR_BILLIONS",
    "ECOMMERCE_SALES_AR",
    "ECOMMERCE_SALES_AR_FULL",
    "ECOMMERCE_SALES_BILLIONS",
    "EPISODE_FACTS",
    "EpisodeFacts",
    "GTMI_IRAQ_SCORE",
    "IMPOSSIBLE_TAX_CEILING_AR",
    "IMPOSSIBLE_TAX_CEILING_MILLIONS",
    "OIL_REVENUE_SHARE_PERCENT",
    "PROFIT_TAX_HIGH_AR",
    "PROFIT_TAX_HIGH_MILLIONS",
    "PROFIT_TAX_LOW_AR",
    "PROFIT_TAX_LOW_MILLIONS",
    "PROFIT_TAX_RANGE_AR",
    "STALE_FIGURES_FORBIDDEN",
    "find_stale_figures",
]
