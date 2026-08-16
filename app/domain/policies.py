"""Politique de décision par défaut : seuil dérivé d'une matrice de coûts.

Pourquoi une matrice de coûts plutôt qu'un seuil arbitraire : le seuil
économiquement optimal s'écrit  t* = C_action / (C_action + C_surstock).
On ne « règle » donc pas le seuil à la main, on le déduit des coûts métier.
"""

from __future__ import annotations

from dataclasses import dataclass

from app.domain import events as ev
from app.domain.entities import OverstockEvaluation
from app.domain.events import DomainEvent
from app.domain.value_objects import RiskLevel


@dataclass(frozen=True)
class CostMatrix:
    """Coûts unitaires relatifs (ratio du prix de vente)."""

    cost_overstock: float  # coût d'une unité invendue (stockage + dépréciation)
    cost_action: float     # coût d'une unité soldée (marge perdue)

    def __post_init__(self) -> None:
        if self.cost_overstock <= 0 or self.cost_action <= 0:
            raise ValueError("Les coûts doivent être strictement positifs")

    @property
    def optimal_threshold(self) -> float:
        return self.cost_action / (self.cost_action + self.cost_overstock)


class CostBasedDecisionPolicy:
    """Émet les Business Events quand les probabilités dépassent les seuils
    économiquement justifiés. Conforme au port DecisionPolicy."""

    name = "cost_based"

    def __init__(
        self,
        cost_matrix: CostMatrix,
        low_stock_coverage_days: float = 7.0,
        high_demand_ratio: float = 1.5,
    ) -> None:
        self._matrix = cost_matrix
        self._low_stock_coverage = low_stock_coverage_days
        self._high_demand_ratio = high_demand_ratio

    def decide(self, evaluation: OverstockEvaluation) -> list[DomainEvent]:
        out: list[DomainEvent] = []
        p_high = evaluation.risk.probability_of(RiskLevel.HIGH)

        if p_high >= self._matrix.optimal_threshold:
            out.append(ev.overstock_detected(evaluation.id, evaluation.product_id, p_high))

        horizon = max(evaluation.context.demand_multiplier, 1e-9)
        daily = evaluation.demand_forecast / max(horizon, 1e-9)
        if daily > 0:
            coverage = evaluation.stock_current / daily
            if coverage < self._low_stock_coverage:
                out.append(ev.low_stock(evaluation.id, evaluation.product_id, coverage))

        if evaluation.stock_current > 0:
            ratio = evaluation.demand_forecast / evaluation.stock_current
            if ratio >= self._high_demand_ratio:
                out.append(ev.high_demand(evaluation.id, evaluation.product_id, ratio))

        return out
