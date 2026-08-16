"""Adaptateur pgmpy : apprentissage de structure (Hill-Climbing + BIC) et
inférence exacte par élimination de variables.

Pourquoi un adaptateur séparé : pgmpy est une dépendance lourde ; le domaine
n'en sait rien. Si pgmpy n'est pas installé, le registre bascule sur
DiscreteBayesianRiskModel sans rien changer d'autre (LSP/OCP).
"""

from __future__ import annotations

from app.domain.value_objects import RiskDistribution, TimeContext
from app.infrastructure.bayesian.discrete_model import (
    DiscreteBayesianRiskModel,
    discretize_days,
    discretize_ratio,
)

try:  # import optionnel — l'adaptateur est inutilisable sans pgmpy
    import pandas as pd
    from pgmpy.estimators import BayesianEstimator, HillClimbSearch
    from pgmpy.inference import VariableElimination
    from pgmpy.models import BayesianNetwork

    _PGMPY_AVAILABLE = True
except ImportError:  # pragma: no cover
    _PGMPY_AVAILABLE = False


class PgmpyRiskModel:
    """Réseau bayésien pgmpy : structure experte par défaut, Hill-Climb/BIC
    en contre-épreuve, CPD par estimateur bayésien (BDeu), inférence exacte.
    """

    name = "pgmpy_bn"
    _EXPERT_EDGES = [
        ("stock_ratio", "overstock_risk"),
        ("days_to_expiry", "overstock_risk"),
        ("period", "overstock_risk"),
    ]

    def __init__(self) -> None:
        if not _PGMPY_AVAILABLE:
            raise RuntimeError(
                "pgmpy non installé — utilisez 'discrete_bn' ou installez pgmpy"
            )
        self._model = None
        self._fallback = DiscreteBayesianRiskModel()

    def fit_structure(self, data: "pd.DataFrame", learn_structure: bool = False) -> None:
        """data : colonnes stock_ratio, days_to_expiry, period, overstock_risk."""
        if learn_structure and len(data) >= 200:
            hc = HillClimbSearch(data)
            best = hc.estimate(scoring_method="bic-d")
            edges = list(best.edges()) or self._EXPERT_EDGES
        else:
            edges = self._EXPERT_EDGES
        model = BayesianNetwork(edges)
        model.fit(data, estimator=BayesianEstimator, prior_type="BDeu")
        model.check_model()
        self._model = VariableElimination(model)

    def evaluate(
        self,
        stock_current: int,
        demand_forecast: float,
        days_to_expiration: int | None,
        context: TimeContext,
    ) -> RiskDistribution:
        if self._model is None:
            # Pas encore entraîné : délégation au modèle discret expert
            return self._fallback.evaluate(
                stock_current, demand_forecast, days_to_expiration, context
            )
        evidence = {
            "stock_ratio": discretize_ratio(stock_current, demand_forecast),
            "days_to_expiry": discretize_days(days_to_expiration),
            "period": context.period.value,
        }
        q = self._model.query(variables=["overstock_risk"], evidence=evidence, show_progress=False)
        states = list(q.state_names["overstock_risk"])
        vals = dict(zip(states, q.values))
        return RiskDistribution(
            low=float(vals.get("low", 0.0)),
            medium=float(vals.get("medium", 0.0)),
            high=float(vals.get("high", 0.0)),
        )
