"""
Stage 10 — Deterministic Indian Personal Income Tax Rule Engine

Rules are versioned by financial year and regime.
The AI assistant MUST NOT be used for authoritative tax calculations.
All amounts are in INR. Results are estimates — clearly labelled.

Sources:
  - Income Tax Act 1961
  - Finance Act 2024 / 2025 (FY2025-26 and FY2026-27 rules)
  - https://incometaxindia.gov.in
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Literal

# ---------------------------------------------------------------------------
# Data structures
# ---------------------------------------------------------------------------

@dataclass
class TaxSlab:
    from_amount: float          # inclusive lower bound
    to_amount: float | None     # None = no upper bound
    rate_pct: float             # tax rate for income within this slab


@dataclass
class TaxRuleSet:
    financial_year: str
    regime: str                 # "new" | "old"
    version: str
    standard_deduction: float
    slabs: list[TaxSlab]
    # 80C limit, 80D limit etc. (old regime only)
    max_80c: float = 150_000
    max_80d_self: float = 25_000
    max_80d_parents: float = 25_000
    max_80ccd_1b: float = 50_000
    max_80tta: float = 10_000
    # Rebate u/s 87A
    rebate_87a_income_limit: float = 700_000
    rebate_87a_max: float = 25_000
    # Surcharge thresholds
    surcharge_thresholds: list[tuple[float, float]] = field(default_factory=list)
    # Health & Education cess rate
    cess_rate_pct: float = 4.0


# ---------------------------------------------------------------------------
# FY2026-27 — New Regime (Finance Act 2025, Section 115BAC)
# ---------------------------------------------------------------------------

FY2627_NEW = TaxRuleSet(
    financial_year="FY2026-27",
    regime="new",
    version="FY2026-27-new-v1",
    standard_deduction=75_000,   # Enhanced in Budget 2024
    slabs=[
        TaxSlab(0,          300_000,  0.0),
        TaxSlab(300_001,    700_000,  5.0),
        TaxSlab(700_001,  1_000_000, 10.0),
        TaxSlab(1_000_001, 1_200_000, 15.0),
        TaxSlab(1_200_001, 1_500_000, 20.0),
        TaxSlab(1_500_001, None,      30.0),
    ],
    rebate_87a_income_limit=700_000,
    rebate_87a_max=25_000,
    surcharge_thresholds=[
        (5_000_000,  10.0),
        (10_000_000, 15.0),
        (20_000_000, 25.0),  # capped at 25% under new regime
        (50_000_000, 25.0),
    ],
    cess_rate_pct=4.0,
)

# ---------------------------------------------------------------------------
# FY2026-27 — Old Regime
# ---------------------------------------------------------------------------

FY2627_OLD = TaxRuleSet(
    financial_year="FY2026-27",
    regime="old",
    version="FY2026-27-old-v1",
    standard_deduction=50_000,
    slabs=[
        TaxSlab(0,          250_000,  0.0),
        TaxSlab(250_001,    500_000,  5.0),
        TaxSlab(500_001,  1_000_000, 20.0),
        TaxSlab(1_000_001, None,     30.0),
    ],
    max_80c=150_000,
    max_80d_self=25_000,
    max_80d_parents=25_000,
    max_80ccd_1b=50_000,
    max_80tta=10_000,
    rebate_87a_income_limit=500_000,
    rebate_87a_max=12_500,
    surcharge_thresholds=[
        (5_000_000,  10.0),
        (10_000_000, 15.0),
        (20_000_000, 25.0),
        (50_000_000, 37.0),
    ],
    cess_rate_pct=4.0,
)

# ---------------------------------------------------------------------------
# FY2025-26 — New Regime
# ---------------------------------------------------------------------------

FY2526_NEW = TaxRuleSet(
    financial_year="FY2025-26",
    regime="new",
    version="FY2025-26-new-v1",
    standard_deduction=75_000,
    slabs=[
        TaxSlab(0,          300_000,  0.0),
        TaxSlab(300_001,    700_000,  5.0),
        TaxSlab(700_001,  1_000_000, 10.0),
        TaxSlab(1_000_001, 1_200_000, 15.0),
        TaxSlab(1_200_001, 1_500_000, 20.0),
        TaxSlab(1_500_001, None,      30.0),
    ],
    rebate_87a_income_limit=700_000,
    rebate_87a_max=25_000,
    surcharge_thresholds=[
        (5_000_000,  10.0),
        (10_000_000, 15.0),
        (20_000_000, 25.0),
        (50_000_000, 25.0),
    ],
    cess_rate_pct=4.0,
)

# ---------------------------------------------------------------------------
# FY2025-26 — Old Regime
# ---------------------------------------------------------------------------

FY2526_OLD = TaxRuleSet(
    financial_year="FY2025-26",
    regime="old",
    version="FY2025-26-old-v1",
    standard_deduction=50_000,
    slabs=[
        TaxSlab(0,          250_000,  0.0),
        TaxSlab(250_001,    500_000,  5.0),
        TaxSlab(500_001,  1_000_000, 20.0),
        TaxSlab(1_000_001, None,     30.0),
    ],
    max_80c=150_000,
    max_80d_self=25_000,
    max_80d_parents=25_000,
    max_80ccd_1b=50_000,
    max_80tta=10_000,
    rebate_87a_income_limit=500_000,
    rebate_87a_max=12_500,
    surcharge_thresholds=[
        (5_000_000,  10.0),
        (10_000_000, 15.0),
        (20_000_000, 25.0),
        (50_000_000, 37.0),
    ],
    cess_rate_pct=4.0,
)

# ---------------------------------------------------------------------------
# Registry
# ---------------------------------------------------------------------------

_RULE_REGISTRY: dict[tuple[str, str], TaxRuleSet] = {
    ("FY2026-27", "new"): FY2627_NEW,
    ("FY2026-27", "old"): FY2627_OLD,
    ("FY2025-26", "new"): FY2526_NEW,
    ("FY2025-26", "old"): FY2526_OLD,
}

SUPPORTED_FINANCIAL_YEARS = ["FY2026-27", "FY2025-26"]


def get_rule_set(financial_year: str, regime: str) -> TaxRuleSet:
    key = (financial_year, regime.lower())
    if key not in _RULE_REGISTRY:
        raise ValueError(
            f"No tax rules for {financial_year} / {regime}. "
            f"Supported: {list(_RULE_REGISTRY.keys())}"
        )
    return _RULE_REGISTRY[key]
