"""Pure premium rating engine (spec: premium-calculation-service.spec.md, 'Rating rules').

No I/O here so the math is trivially unit-testable.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

from suraksha_common.errors import BusinessRuleError
from suraksha_common.money import to_money

GST_RATE = Decimal("0.18")
SMOKER_RATE = Decimal("0.25")
RIDER_RATES: dict[str, Decimal] = {
    "CRITICAL_ILLNESS": Decimal("0.15"),
    "ACCIDENTAL_DEATH": Decimal("0.08"),
}
LIFE_AND_HEALTH = frozenset({"HEALTH", "LIFE"})
AGE_BANDS: list[tuple[int, Decimal]] = [  # (minimum age of band, loading)
    (60, Decimal("1.00")),
    (45, Decimal("0.50")),
    (30, Decimal("0.20")),
    (0, Decimal("0.00")),
]


@dataclass(frozen=True)
class ProductTerms:
    category: str
    base_rate_per_thousand: Decimal
    min_sum_insured: Decimal
    max_sum_insured: Decimal
    min_age: int
    max_age: int
    allowed_terms: tuple[int, ...]


@dataclass(frozen=True)
class Breakdown:
    base_premium: Decimal
    age_loading: Decimal
    smoker_loading: Decimal
    rider_premium: Decimal
    annual_premium: Decimal
    gst: Decimal
    total_payable: Decimal


def age_band_loading(age: int) -> Decimal:
    for minimum, loading in AGE_BANDS:
        if age >= minimum:
            return loading
    return Decimal("0")


def validate(
    terms: ProductTerms, *, age: int, sum_insured: Decimal, term_years: int, riders: list[str]
) -> None:
    if not terms.min_age <= age <= terms.max_age:
        raise BusinessRuleError(
            "AGE_OUT_OF_RANGE", f"Age must be between {terms.min_age} and {terms.max_age}"
        )
    if not terms.min_sum_insured <= sum_insured <= terms.max_sum_insured:
        raise BusinessRuleError(
            "SUM_INSURED_OUT_OF_RANGE",
            f"Sum insured must be between {terms.min_sum_insured} and {terms.max_sum_insured}",
        )
    if term_years not in terms.allowed_terms:
        raise BusinessRuleError(
            "TERM_NOT_ALLOWED", f"Term must be one of {list(terms.allowed_terms)} years"
        )
    if riders and terms.category not in LIFE_AND_HEALTH:
        raise BusinessRuleError("RIDER_NOT_ALLOWED", "Riders are only available on HEALTH/LIFE")


def calculate(
    terms: ProductTerms,
    *,
    age: int,
    sum_insured: Decimal,
    term_years: int,
    smoker: bool,
    riders: list[str],
) -> Breakdown:
    validate(terms, age=age, sum_insured=sum_insured, term_years=term_years, riders=riders)
    base = to_money(sum_insured / Decimal(1000) * terms.base_rate_per_thousand)
    age_loading = to_money(base * age_band_loading(age))
    smoker_loading = (
        to_money(base * SMOKER_RATE)
        if smoker and terms.category in LIFE_AND_HEALTH
        else to_money(0)
    )
    rider_premium = to_money(base * sum((RIDER_RATES[r] for r in riders), Decimal(0)))
    annual = to_money(base + age_loading + smoker_loading + rider_premium)
    gst = to_money(annual * GST_RATE)
    return Breakdown(
        base_premium=base,
        age_loading=age_loading,
        smoker_loading=smoker_loading,
        rider_premium=rider_premium,
        annual_premium=annual,
        gst=gst,
        total_payable=to_money(annual + gst),
    )
