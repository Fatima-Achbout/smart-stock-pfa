"""Forecaster Ridge (scikit-learn) avec features calendaires et retardées.

Pourquoi Ridge et pas plus exotique : baseline régularisée interprétable,
stable sur petites séries, validation croisée temporelle native. Tout modèle
plus complexe doit battre celui-ci ET le naïf saisonnier (cf. plan §10).
"""

from __future__ import annotations

from typing import Sequence

from app.domain.entities import DemandForecast, Sale
from app.infrastructure.forecasting.baselines import SeasonalNaiveForecaster

try:
    import numpy as np
    from sklearn.linear_model import Ridge
    from sklearn.pipeline import make_pipeline
    from sklearn.preprocessing import StandardScaler

    _SKLEARN_AVAILABLE = True
except ImportError:  # pragma: no cover
    _SKLEARN_AVAILABLE = False


class RidgeForecaster:
    """Régression Ridge sur features : jour de semaine (one-hot), lag 1/7,
    moyenne mobile 7j, tendance linéaire. Repli sur le naïf saisonnier si la
    série est trop courte (< 21 points) ou si sklearn est absent.
    """

    name = "ridge"
    min_points = 21

    def __init__(self) -> None:
        self._fallback = SeasonalNaiveForecaster()

    def forecast(self, history: Sequence[Sale], horizon_days: int) -> DemandForecast:
        if not _SKLEARN_AVAILABLE or len(history) < self.min_points:
            return self._fallback.forecast(history, horizon_days)

        from collections import defaultdict

        by_day: dict = defaultdict(float)
        for s in history:
            by_day[s.sold_at.date()] += s.quantity.value
        days = sorted(by_day)
        y = np.array([by_day[d] for d in days], dtype=float)
        if len(y) < self.min_points:
            return self._fallback.forecast(history, horizon_days)

        X = self._features(days, y)
        model = make_pipeline(StandardScaler(), Ridge(alpha=1.0))
        model.fit(X, y)

        # Prévision itérative jour par jour (récursive)
        history_vals = list(y)
        preds: list[float] = []
        last_day = days[-1]
        for i in range(1, horizon_days + 1):
            from datetime import timedelta

            d = last_day + timedelta(days=i)
            lag1 = history_vals[-1]
            lag7 = history_vals[-7] if len(history_vals) >= 7 else float(np.mean(history_vals))
            ma7 = float(np.mean(history_vals[-7:]))
            trend = len(history_vals)
            wd = [1.0 if d.weekday() == k else 0.0 for k in range(7)]
            x = np.array([[lag1, lag7, ma7, trend, *wd]])
            pred = max(0.0, float(model.predict(x)[0]))
            preds.append(pred)
            history_vals.append(pred)

        expected = float(np.sum(preds))
        resid = y - model.predict(X)
        sigma = float(np.std(resid)) if len(resid) > 1 else expected * 0.1
        width = 1.28 * sigma * (horizon_days ** 0.5)
        return DemandForecast(
            product_id=history[0].product_id,
            horizon_days=horizon_days,
            expected_quantity=expected,
            interval_low=max(0.0, expected - width),
            interval_high=expected + width,
            model_name=self.name,
        )

    @staticmethod
    def _features(days: list, y: "np.ndarray") -> "np.ndarray":
        rows = []
        for i, d in enumerate(days):
            lag1 = y[i - 1] if i >= 1 else y[0]
            lag7 = y[i - 7] if i >= 7 else y[0]
            ma7 = float(np.mean(y[max(0, i - 6): i + 1]))
            wd = [1.0 if d.weekday() == k else 0.0 for k in range(7)]
            rows.append([lag1, lag7, ma7, float(i), *wd])
        return np.array(rows)
