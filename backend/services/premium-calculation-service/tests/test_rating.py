"""Unit tests for the pure rating engine (spec: Rating rules)."""

from __future__ import annotations

from decimal import Decimal

import pytest

from app.rating import ProductTerms, age_band_loading, calculate
from suraksha_common.errors import BusinessRuleError

HEALTH = ProductTerms("HEALTH", Decimal("2.5"), Decimal(100000), Decimal(5000000), 18, 65, (1, 3))
MOTOR = ProductTerms("MOTOR", Decimal("22"), Decimal(100000), Decimal(3000000), 18, 75, (1,))


def test_spec_worked_example() -> None:
    b = calculate(
        HEALTH,
        age=35,
        sum_insured=Decimal(500000),
        term_years=1,
        smoker=True,
        riders=["CRITICAL_ILLNESS"],
    )
    assert b.base_premium == Decimal("1250.00")
    assert b.age_loading == Decimal("250.00")
    assert b.smoker_loading == Decimal("312.50")
    assert b.rider_premium == Decimal("187.50")
    assert b.annual_premium == Decimal("2000.00")
    assert b.gst == Decimal("360.00")
    assert b.total_payable == Decimal("2360.00")


@pytest.mark.parametrize(
    ("age", "loading"),
    [
        (18, "0.00"),
        (29, "0.00"),
        (30, "0.20"),
        (44, "0.20"),
        (45, "0.50"),
        (59, "0.50"),
        (60, "1.00"),
        (100, "1.00"),
    ],
)
def test_age_bands(age: int, loading: str) -> None:
    assert age_band_loading(age) == Decimal(loading)


def test_smoker_loading_not_applied_to_motor() -> None:
    b = calculate(MOTOR, age=25, sum_insured=Decimal(500000), term_years=1, smoker=True, riders=[])
    assert b.smoker_loading == Decimal("0.00")
    assert b.base_premium == Decimal("11000.00")
    assert b.total_payable == Decimal("12980.00")


def test_both_riders_and_rounding() -> None:
    b = calculate(
        HEALTH,
        age=20,
        sum_insured=Decimal("123457"),
        term_years=3,
        smoker=False,
        riders=["CRITICAL_ILLNESS", "ACCIDENTAL_DEATH"],
    )
    assert b.base_premium == Decimal("308.64")  # 308.6425 -> 308.64
    assert b.rider_premium == Decimal("70.99")  # 308.64 * 0.23 = 70.9872
    assert b.total_payable == b.annual_premium + b.gst


@pytest.mark.parametrize(
    ("kwargs", "code"),
    [
        ({"age": 17}, "AGE_OUT_OF_RANGE"),
        ({"age": 66}, "AGE_OUT_OF_RANGE"),
        ({"sum_insured": Decimal(99999)}, "SUM_INSURED_OUT_OF_RANGE"),
        ({"sum_insured": Decimal(5000001)}, "SUM_INSURED_OUT_OF_RANGE"),
        ({"term_years": 2}, "TERM_NOT_ALLOWED"),
    ],
)
def test_validation_errors(kwargs: dict[str, object], code: str) -> None:
    args: dict[str, object] = {
        "age": 30,
        "sum_insured": Decimal(500000),
        "term_years": 1,
        "smoker": False,
        "riders": [],
    }
    args.update(kwargs)
    with pytest.raises(BusinessRuleError) as exc:
        calculate(HEALTH, **args)  # type: ignore[arg-type]
    assert exc.value.code == code


def test_rider_not_allowed_on_motor() -> None:
    with pytest.raises(BusinessRuleError) as exc:
        calculate(
            MOTOR,
            age=30,
            sum_insured=Decimal(500000),
            term_years=1,
            smoker=False,
            riders=["ACCIDENTAL_DEATH"],
        )
    assert exc.value.code == "RIDER_NOT_ALLOWED"
