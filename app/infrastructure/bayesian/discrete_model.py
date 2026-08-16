"""Modèle bayésien discret de risque de surstock — implémentation autonome.

Structure du réseau (experte) :
    StockRatio ──┐
    DaysToExpiry ─┼─► OverstockRisk ∈ {low, medium, high}
    Period ──────┘

Pourquoi une implémentation pure-Python en plus de pgmpy : le cœur probabiliste
doit être exécutable et testable partout (CI minimale, démo sans dépendances
lourdes). Les CPD sont des tables discrètes apprises par comptage lissé
(estimateur bayésien, prior de Laplace) — exactement ce que fait pgmpy en MLE.
"""

from __future__ import annotations

from collections import defaultdict
from typing import Iterable

from app.domain.value_objects import RiskDistribution, SeasonPeriod, TimeContext


def discretize_ratio(stock_current: int, demand_forecast: float, horizon_days: int = 30) -> str:
    """Ratio couverture = stock / demande attendue sur l'horizon."""
    if demand_forecast <= 0:
        return "very_high"
    ratio = stock_current / (demand_forecast + 1e-9)
    if ratio < 0.8:
        return "low"
    if ratio < 1.5:
        return "medium"
    if ratio < 3.0:
        return "high"
    return "very_high"


def discretize_days(days: int | None) -> str:
    if days is None:
        return "none"
    if days < 0:
        return "expired"
    if days <= 15:
        return "critical"
    if days <= 45:
        return "short"
    return "long"


class DiscreteBayesianRiskModel:
    """Réseau bayésien discret avec CPD par défaut expertes + apprentissage
    bayésien (comptage lissé) quand des données étiquetées sont fournies.
    """

    name = "discrete_bn"

    RATIO_STATES = ("low", "medium", "high", "very_high")
    EXPIRY_STATES = ("expired", "critical", "short", "long", "none")

    # P(high | ratio) — expertise métier initiale, ré-estimée par les données
    _P_HIGH_BY_RATIO = {"low": 0.02, "medium": 0.10, "high": 0.55, "very_high": 0.85}
    _P_MED_BY_RATIO = {"low": 0.08, "medium": 0.30, "high": 0.30, "very_high": 0.12}

    # Modulateur d'expiration : multiplie le logit du risque élevé
    _EXPIRY_WEIGHT = {"expired": 1.6, "critical": 1.35, "short": 1.15, "long": 0.85, "none": 0.75}

    # Modulateur de période : haute saison réduit le risque (demande attendue forte)
    _PERIOD_WEIGHT = {
        SeasonPeriod.NEW_YEAR: 0.80,
        SeasonPeriod.RAMADAN: 0.75,
        SeasonPeriod.SUMMER: 0.90,
        SeasonPeriod.BACK_TO_SCHOOL: 0.88,
        SeasonPeriod.BLACK_FRIDAY: 0.70,
        SeasonPeriod.END_OF_YEAR: 0.78,
        SeasonPeriod.REGULAR: 1.00,
    }

    def __init__(self, smoothing: float = 1.0) -> None:
        self._smoothing = smoothing
        # Comptes appris : (ratio, expiry, period) -> {level: count}
        self._counts: dict[tuple[str, str, str], dict[str, float]] = defaultdict(
            lambda: {"low": 0.0, "medium": 0.0, "high": 0.0}
        )
        self._fitted = False

    # ---------------------------------------------------------------- fit
    def fit(self, samples: Iterable[tuple[int, float, int | None, TimeContext, str]]) -> None:
        """Apprentissage bayésien des CPD à partir d'exemples étiquetés.

        samples : (stock, demande_prévue, jours_avant_expiration, contexte, label)
        label ∈ {"low", "medium", "high"}.
        """
        for stock, demand, days, ctx, label in samples:
            if label not in ("low", "medium", "high"):
                raise ValueError(f"Label inconnu : {label}")
            key = (
                discretize_ratio(stock, demand),
                discretize_days(days),
                ctx.period.value,
            )
            self._counts[key][label] += 1.0
        self._fitted = True

    # ------------------------------------------------------------ inference
    def evaluate(
        self,
        stock_current: int,
        demand_forecast: float,
        days_to_expiration: int | None,
        context: TimeContext,
    ) -> RiskDistribution:
        ratio = discretize_ratio(stock_current, demand_forecast)
        expiry = discretize_days(days_to_expiration)

        if self._fitted:
            dist = self._posterior_from_counts(ratio, expiry, context.period.value)
            if dist is not None:
                return dist

        # CPD expertes : P(high|ratio) modulé par expiration et période
        p_high = self._P_HIGH_BY_RATIO[ratio]
        p_med = self._P_MED_BY_RATIO[ratio]
        w = self._EXPIRY_WEIGHT[expiry] * self._PERIOD_WEIGHT[context.period]
        # Modulation multiplicative sur les cotes (odds), bornée
        odds = p_high / max(1e-9, 1.0 - p_high)
        p_high = min(0.99, (odds * w) / (1.0 + odds * w))
        p_med = min(0.99 - p_high, p_med * (2.0 - w) * 0.6)
        p_med = max(0.0, p_med)
        p_low = max(0.0, 1.0 - p_high - p_med)
        total = p_low + p_med + p_high
        return RiskDistribution(low=p_low / total, medium=p_med / total, high=p_high / total)

    def _posterior_from_counts(
        self, ratio: str, expiry: str, period: str
    ) -> RiskDistribution | None:
        """Inférence par marginalisation sur les clés observées (back-off
        hiérarchique : clé complète → sans période → sans expiration)."""
        for key_pattern in (
            lambda k: k == (ratio, expiry, period),
            lambda k: k[0] == ratio and k[1] == expiry,
            lambda k: k[0] == ratio,
        ):
            tot = {"low": self._smoothing, "medium": self._smoothing, "high": self._smoothing}
            matched = False
            for key, counts in self._counts.items():
                if key_pattern(key):
                    matched = True
                    for level in tot:
                        tot[level] += counts[level]
            if matched:
                s = sum(tot.values())
                return RiskDistribution(
                    low=tot["low"] / s, medium=tot["medium"] / s, high=tot["high"] / s
                )
        return None
