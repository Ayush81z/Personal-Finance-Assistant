"""
Stage 10 — Deterministic Tax Calculation Engine

All calculations are deterministic Python arithmetic — no ML, no LLM.
Every result is labelled as an estimate.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from app.modules.tax.rules import TaxRuleSet, get_rule_set


@dataclass
class SlabDetail:
    from_amount: float
    to_amount: float | None
    rate_pct: float
    taxable_in_slab: float
    tax_on_slab: float


@dataclass
class TaxCalculationResult:
    financial_year: str
    regime: str
    rule_version: str
    gross_total_income: float
    standard_deduction: float
    total_deductions: float
    taxable_income: float
    slabs: list[SlabDetail]
    tax_before_rebate: float
    rebate_87a: float
    tax_after_rebate: float
    surcharge: float
    health_education_cess: float
    total_tax_liability: float
    tds_already_deducted: float
    advance_tax_paid: float
    net_tax_payable: float
    is_estimate: bool = True
    estimate_note: str = (
        "This is an estimate based on the inputs provided. Consult a qualified tax professional "
        "for authoritative tax advice. Actual liability may differ based on specific exemptions, "
        "employer declarations, and final assessment."
    )


def _apply_slabs(taxable_income: float, rule: TaxRuleSet) -> tuple[list[SlabDetail], float]:
    """Apply progressive tax slabs. Returns (slab_details, total_tax_before_rebate)."""
    details: list[SlabDetail] = []
    total_tax = 0.0
    remaining = taxable_income

    for slab in rule.slabs:
        if remaining <= 0:
            break
        lower = slab.from_amount
        upper = slab.to_amount
        if taxable_income <= lower - 1:
            break
        effective_upper = upper if upper is not None else float("inf")
        taxable_in_slab = min(remaining, effective_upper - lower + 1)
        taxable_in_slab = max(0.0, taxable_in_slab)
        tax_in_slab = round(taxable_in_slab * slab.rate_pct / 100, 2)
        details.append(SlabDetail(
            from_amount=lower,
            to_amount=upper,
            rate_pct=slab.rate_pct,
            taxable_in_slab=round(taxable_in_slab, 2),
            tax_on_slab=tax_in_slab,
        ))
        total_tax += tax_in_slab
        remaining -= taxable_in_slab

    return details, round(total_tax, 2)


def _compute_surcharge(tax: float, gross_income: float, rule: TaxRuleSet) -> float:
    """Compute surcharge based on gross income thresholds."""
    surcharge_rate = 0.0
    for threshold, rate in rule.surcharge_thresholds:
        if gross_income > threshold:
            surcharge_rate = rate
        else:
            break
    return round(tax * surcharge_rate / 100, 2)


def _compute_deductions_old_regime(
    deductions_input: dict[str, float], rule: TaxRuleSet
) -> float:
    """Compute total allowable deductions under the old regime."""
    sec_80c = min(deductions_input.get("section_80c", 0), rule.max_80c)
    sec_80d = min(deductions_input.get("section_80d", 0), rule.max_80d_self)
    sec_80ccd = min(deductions_input.get("section_80ccd_1b", 0), rule.max_80ccd_1b)
    sec_80tta = min(deductions_input.get("section_80tta", 0), rule.max_80tta)
    hra = max(0, deductions_input.get("hra_exempt", 0))
    lta = max(0, deductions_input.get("lta_exempt", 0))
    other = max(0, deductions_input.get("other_deductions", 0))
    return round(sec_80c + sec_80d + sec_80ccd + sec_80tta + hra + lta + other, 2)


def calculate_tax(
    financial_year: str,
    regime: str,
    gross_salary_income: float,
    other_income: float,
    tds_already_deducted: float,
    advance_tax_paid: float,
    deductions_input: dict[str, float],
    age: int = 30,
) -> TaxCalculationResult:
    """
    Calculate Indian personal income tax deterministically.

    Parameters
    ----------
    financial_year : e.g. "FY2026-27"
    regime         : "new" or "old"
    gross_salary_income : Annual gross salary (₹)
    other_income   : Other income sources (₹)
    tds_already_deducted : TDS deducted by employer/bank (₹)
    advance_tax_paid : Advance tax already paid (₹)
    deductions_input : Dict of deduction amounts (applies only to old regime)
    age            : Taxpayer's age (affects senior/super-senior citizen slabs — not modelled here)
    """
    rule = get_rule_set(financial_year, regime)

    gross_total_income = round(gross_salary_income + other_income, 2)

    # Standard deduction (from salary income only, capped at salary income)
    std_deduction = min(rule.standard_deduction, gross_salary_income)

    # Chapter VI-A deductions — only applicable under old regime
    if regime.lower() == "old":
        chapter_via = _compute_deductions_old_regime(deductions_input, rule)
    else:
        chapter_via = 0.0

    total_deductions = round(std_deduction + chapter_via, 2)
    taxable_income = max(0.0, round(gross_total_income - total_deductions, 2))

    slab_details, tax_before_rebate = _apply_slabs(taxable_income, rule)

    # Rebate u/s 87A
    rebate = 0.0
    if taxable_income <= rule.rebate_87a_income_limit:
        rebate = min(tax_before_rebate, rule.rebate_87a_max)
    rebate = round(rebate, 2)

    tax_after_rebate = round(max(0.0, tax_before_rebate - rebate), 2)

    # Surcharge
    surcharge = _compute_surcharge(tax_after_rebate, gross_total_income, rule)

    # Health & Education Cess
    cess = round((tax_after_rebate + surcharge) * rule.cess_rate_pct / 100, 2)

    total_tax = round(tax_after_rebate + surcharge + cess, 2)
    net_payable = round(max(0.0, total_tax - tds_already_deducted - advance_tax_paid), 2)

    return TaxCalculationResult(
        financial_year=financial_year,
        regime=regime,
        rule_version=rule.version,
        gross_total_income=gross_total_income,
        standard_deduction=std_deduction,
        total_deductions=total_deductions,
        taxable_income=taxable_income,
        slabs=slab_details,
        tax_before_rebate=tax_before_rebate,
        rebate_87a=rebate,
        tax_after_rebate=tax_after_rebate,
        surcharge=surcharge,
        health_education_cess=cess,
        total_tax_liability=total_tax,
        tds_already_deducted=tds_already_deducted,
        advance_tax_paid=advance_tax_paid,
        net_tax_payable=net_payable,
    )


def compare_regimes(
    financial_year: str,
    gross_salary_income: float,
    other_income: float,
    tds_already_deducted: float,
    advance_tax_paid: float,
    deductions_input: dict[str, float],
    age: int = 30,
) -> tuple[TaxCalculationResult, TaxCalculationResult, str, float, str]:
    """
    Calculate under both regimes and recommend the lower-tax option.

    Returns (old_result, new_result, recommended_regime, saving, reason)
    """
    old = calculate_tax(
        financial_year, "old", gross_salary_income, other_income,
        tds_already_deducted, advance_tax_paid, deductions_input, age,
    )
    new = calculate_tax(
        financial_year, "new", gross_salary_income, other_income,
        tds_already_deducted, advance_tax_paid, {}, age,
    )

    if new.total_tax_liability <= old.total_tax_liability:
        saving = round(old.total_tax_liability - new.total_tax_liability, 2)
        reason = (
            f"New regime saves ₹{saving:,.0f} in this scenario. "
            "New regime is simpler and benefits high earners with limited deductions."
        )
        return old, new, "new", saving, reason
    else:
        saving = round(new.total_tax_liability - old.total_tax_liability, 2)
        reason = (
            f"Old regime saves ₹{saving:,.0f} in this scenario. "
            "Old regime is beneficial when total deductions exceed the new regime's lower slabs advantage."
        )
        return old, new, "old", saving, reason
