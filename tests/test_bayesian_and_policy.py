"""Tests du modèle bayésien discret et de la politique de décision."""

from app.domain.policies import CostBasedDecisionPolicy, CostMatrix
from app.domain.entities import OverstockEvaluation
from app.domain.value_objects import RiskDistribution, SeasonPeriod, TimeContext
from app.infrastructure.bayesian.discrete_model import (
    DiscreteBayesianRiskModel,
    discretize_days,
    discretize_ratio,
)

REGULAR = TimeContext(SeasonPeriod.REGULAR, 1.0, 0.4)
NEW_YEAR = TimeContext(SeasonPeriod.NEW_YEAR, 1.3, 0.9)


def test_discretize_ratio():
    assert discretize_ratio(100, 200) == "low"
    assert discretize_ratio(150, 150) == "medium"
    assert discretize_ratio(400, 200) == "high"
    assert discretize_ratio(1000, 200) == "very_high"
    assert discretize_ratio(100, 0) == "very_high"


def test_discretize_days():
    assert discretize_days(None) == "none"
    assert discretize_days(-3) == "expired"
    assert discretize_days(10) == "critical"
    assert discretize_days(30) == "short"
    assert discretize_days(90) == "long"


def test_high_stock_low_demand_is_high_risk():
    model = DiscreteBayesianRiskModel()
    # Cas du plan : stock 1000, demande 150, expiration 20 jours
    dist = model.evaluate(stock_current=1000, demand_forecast=150,
                          days_to_expiration=20, context=REGULAR)
    assert dist.high > 0.5


def test_low_stock_high_demand_is_low_risk():
    model = DiscreteBayesianRiskModel()
    dist = model.evaluate(stock_current=50, demand_forecast=500,
                          days_to_expiration=200, context=REGULAR)
    assert dist.high < 0.1


def test_peak_season_reduces_overstock_risk():
    model = DiscreteBayesianRiskModel()
    regular = model.evaluate(800, 300, 60, REGULAR)
    new_year = model.evaluate(800, 300, 60, NEW_YEAR)
    assert new_year.high < regular.high


def test_bayesian_learning_updates_posterior():
    model = DiscreteBayesianRiskModel()
    samples = [(900, 100, 10, REGULAR, "high")] * 30
    model.fit(samples)
    dist = model.evaluate(900, 100, 10, REGULAR)
    assert dist.high > 0.8


def test_distribution_always_normalized():
    model = DiscreteBayesianRiskModel()
    for stock in (0, 50, 500, 5000):
        for demand in (0.0, 10.0, 500.0):
            for days in (None, -1, 5, 100):
                d = model.evaluate(stock, demand, days, REGULAR)
                assert abs(d.low + d.medium + d.high - 1.0) < 1e-6


# ------------------------------------------------------------------ politique

def make_eval(p_high: float, stock: int = 1000, demand: float = 150) -> OverstockEvaluation:
    return OverstockEvaluation(
        product_id="p1", forecast_id="f1",
        risk=RiskDistribution(low=0.05, medium=0.95 - p_high, high=p_high),
        context=REGULAR, stock_current=stock, demand_forecast=demand,
        days_to_expiration=20,
    )


def test_threshold_derived_from_cost_matrix():
    m = CostMatrix(cost_overstock=0.30, cost_action=0.10)
    # t* = 0.10 / (0.10 + 0.30) = 0.25
    assert abs(m.optimal_threshold - 0.25) < 1e-9


def test_policy_emits_overstock_above_threshold():
    policy = CostBasedDecisionPolicy(CostMatrix(0.30, 0.10))
    events = policy.decide(make_eval(p_high=0.92))
    assert any(e.event_type == "SURSTOCK_DETECTED" for e in events)


def test_policy_silent_below_threshold():
    policy = CostBasedDecisionPolicy(CostMatrix(0.30, 0.10))
    events = policy.decide(make_eval(p_high=0.05, stock=100, demand=90))
    assert not any(e.event_type == "SURSTOCK_DETECTED" for e in events)
