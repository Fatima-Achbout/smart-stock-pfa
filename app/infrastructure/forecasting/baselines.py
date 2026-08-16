"""Baselines de prévision : naïf et naïf saisonnier.

Pourquoi des baselines imposées : tout modèle complexe doit battre le naïf
saisonnier (MASE < 1) pour être retenu — c'est le garde-fou anti-sur-ingénierie.
Ces implémentations sont en pur Python/numpy : zéro dépendance, déterministes.
"""

from __future__ import annotations

from datetime import date
from statistics import mean, pstdev
from typing import Sequence

from app.domain.entities import DemandForecast, Sale


def _daily_series(history: Sequence[Sale]) -> list[float]:
    """Agrège les ventes en série quotidienne ordonnée."""
    by_day: dict[date, float] = {}
    for s in history:
        d = s.sold_at.date()
        by_day[d] = by_day.get(d, 0.0) + s.quantity.value
    return [by_day[d] for d in sorted(by_day)]


class NaiveForecaster:
    """Prévision = moyenne des ventes quotidiennes observées × horizon."""

    name = "naive"

    def forecast(self, history: Sequence[Sale], horizon_days: int) -> DemandForecast:
        series = _daily_series(history)
        daily = mean(series) if series else 0.0
        sigma = pstdev(series) if len(series) > 1 else daily * 0.2
        expected = daily * horizon_days
        width = 1.28 * sigma * (horizon_days ** 0.5)  # intervalle ~80 %
        return DemandForecast(
            product_id=history[0].product_id if history else "",
            horizon_days=horizon_days,
            expected_quantity=max(0.0, expected),
            interval_low=max(0.0, expected - width),
            interval_high=expected + width,
            model_name=self.name,
        )


class SeasonalNaiveForecaster:
    """Naïf saisonnier hebdomadaire : moyenne par jour de semaine, lissée."""

    name = "seasonal_naive"
    season_length = 7

    def forecast(self, history: Sequence[Sale], horizon_days: int) -> DemandForecast:
        by_day: dict[date, float] = {}
        for s in history:
            d = s.sold_at.date()
            by_day[d] = by_day.get(d, 0.0) + s.quantity.value

        if not by_day:
            return DemandForecast(
                product_id="", horizon_days=horizon_days, expected_quantity=0.0,
                interval_low=0.0, interval_high=0.0, model_name=self.name,
            )

        # Profil moyen par jour de semaine
        weekday_sums: dict[int, list[float]] = {i: [] for i in range(7)}
        for d, q in sorted(by_day.items()):
            weekday_sums[d.weekday()].append(q)
        profile = {wd: (mean(vals) if vals else 0.0) for wd, vals in weekday_sums.items()}
        global_mean = mean(by_day.values())
        # Lissage : profil saisonnier + moyenne globale (robuste aux séries courtes)
        smoothed = {wd: 0.6 * profile[wd] + 0.4 * global_mean for wd in range(7)}

        last_day = max(by_day)
        expected = sum(
            smoothed[(last_day.weekday() + 1 + i) % 7] for i in range(horizon_days)
        )
        sigma = pstdev(list(by_day.values())) if len(by_day) > 1 else global_mean * 0.2
        width = 1.28 * sigma * (horizon_days ** 0.5)
        return DemandForecast(
            product_id=history[0].product_id,
            horizon_days=horizon_days,
            expected_quantity=max(0.0, expected),
            interval_low=max(0.0, expected - width),
            interval_high=expected + width,
            model_name=self.name,
        )
