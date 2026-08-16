"""Tests du domaine pur — aucune dépendance externe, exécutables partout."""

from datetime import date, timedelta

import pytest

from app.domain.entities import Product
from app.domain.value_objects import (
    Probability,
    Quantity,
    RiskDistribution,
    RiskLevel,
    SeasonPeriod,
    TimeContext,
)


def make_product(**kw) -> Product:
    defaults = dict(
        sku="JUS-ORG-1L", name="Jus d'orange 1L", category="boissons",
        unit_price=12.5, stock_current=Quantity(1000),
        stock_min=Quantity(100), stock_max=Quantity(2000),
        expiration_date=date.today() + timedelta(days=20),
    )
    defaults.update(kw)
    return Product(**defaults)


def test_quantity_rejects_negative():
    with pytest.raises(ValueError):
        Quantity(-1)


def test_probability_bounds():
    with pytest.raises(ValueError):
        Probability(1.01)
    assert Probability(0.5).value == 0.5


def test_risk_distribution_must_sum_to_one():
    with pytest.raises(ValueError):
        RiskDistribution(low=0.5, medium=0.5, high=0.5)
    dist = RiskDistribution(low=0.05, medium=0.10, high=0.85)
    assert dist.expected_level() is RiskLevel.HIGH
    assert dist.probability_of(RiskLevel.HIGH) == 0.85


def test_product_invariants():
    with pytest.raises(ValueError):
        make_product(stock_min=Quantity(500), stock_max=Quantity(100))
    with pytest.raises(ValueError):
        make_product(unit_price=-1)
    with pytest.raises(ValueError):
        make_product(sku="  ")


def test_days_until_expiration():
    p = make_product()
    assert p.days_until_expiration(date.today()) == 20
    p2 = make_product(expiration_date=None)
    assert p2.days_until_expiration(date.today()) is None


def test_coverage_days():
    p = make_product(stock_current=Quantity(100))
    assert p.coverage_days(10.0) == 10.0
    assert p.coverage_days(0.0) == float("inf")


def test_time_context_invariants():
    with pytest.raises(ValueError):
        TimeContext(SeasonPeriod.REGULAR, demand_multiplier=0.0, marketing_priority=0.5)
    with pytest.raises(ValueError):
        TimeContext(SeasonPeriod.REGULAR, demand_multiplier=1.0, marketing_priority=1.5)
