"""Tests des forecasters : cohérence des intervalles, ordre de grandeur (MASE)."""

from datetime import date, datetime, time, timedelta, timezone

from app.domain.entities import Sale
from app.domain.value_objects import Quantity
from app.infrastructure.forecasting.baselines import (
    NaiveForecaster,
    SeasonalNaiveForecaster,
)


def make_history(daily: float, days: int = 60, product_id: str = "p1") -> list[Sale]:
    today = date.today()
    return [
        Sale(
            product_id=product_id, quantity=Quantity(int(daily)), unit_price=10.0,
            sold_at=datetime.combine(today - timedelta(days=i), time(12), tzinfo=timezone.utc),
        )
        for i in range(1, days + 1)
    ]


def test_naive_forecast_magnitude():
    f = NaiveForecaster().forecast(make_history(10), horizon_days=30)
    assert 250 <= f.expected_quantity <= 350
    assert f.interval_low <= f.expected_quantity <= f.interval_high
    assert f.interval_low >= 0


def test_seasonal_forecast_magnitude():
    f = SeasonalNaiveForecaster().forecast(make_history(10), horizon_days=30)
    assert 250 <= f.expected_quantity <= 350


def test_empty_history_is_safe():
    f = SeasonalNaiveForecaster().forecast([], horizon_days=30)
    assert f.expected_quantity == 0.0
    assert f.interval_low == 0.0


def test_forecast_determinism():
    h = make_history(12)
    a = SeasonalNaiveForecaster().forecast(h, 14)
    b = SeasonalNaiveForecaster().forecast(h, 14)
    assert a.expected_quantity == b.expected_quantity
