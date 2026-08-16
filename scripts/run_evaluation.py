"""Harnais d'évaluation : calcule les métriques du plan (§12) sur les données
simulées et exporte les résultats en JSON dans artifacts/eval/.

Usage : python scripts/run_evaluation.py
"""

from __future__ import annotations

import json
import math
import sys
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.domain.value_objects import SeasonPeriod, TimeContext
from app.infrastructure.bayesian.discrete_model import DiscreteBayesianRiskModel
from app.infrastructure.forecasting.baselines import (
    NaiveForecaster,
    SeasonalNaiveForecaster,
)
from app.infrastructure.simulation.erp_simulator import ErpSimulator
from scripts.seed import build_catalog

ARTIFACTS = Path("artifacts/eval")


def mae(preds: list[float], actuals: list[float]) -> float:
    return sum(abs(p - a) for p, a in zip(preds, actuals)) / max(1, len(actuals))


def rmse(preds: list[float], actuals: list[float]) -> float:
    return math.sqrt(sum((p - a) ** 2 for p, a in zip(preds, actuals)) / max(1, len(actuals)))


def mase(preds: list[float], actuals: list[float], history: list[float]) -> float:
    """MASE : erreur du modèle / erreur du naïf sur l'historique (seuil plan : < 0.85)."""
    naive_err = sum(abs(history[i] - history[i - 1]) for i in range(1, len(history)))
    naive_err /= max(1, len(history) - 1)
    return mae(preds, actuals) / max(naive_err, 1e-9)


def brier(probs: list[float], labels: list[int]) -> float:
    return sum((p - y) ** 2 for p, y in zip(probs, labels)) / max(1, len(labels))


def ece(probs: list[float], labels: list[int], bins: int = 10) -> float:
    """Expected Calibration Error (seuil plan : < 0.08)."""
    total = len(labels)
    err = 0.0
    for b in range(bins):
        lo, hi = b / bins, (b + 1) / bins
        idx = [i for i, p in enumerate(probs) if lo <= p < hi]
        if not idx:
            continue
        conf = sum(probs[i] for i in idx) / len(idx)
        acc = sum(labels[i] for i in idx) / len(idx)
        err += (len(idx) / max(1, total)) * abs(acc - conf)
    return err


def main() -> None:
    ARTIFACTS.mkdir(parents=True, exist_ok=True)
    sim = ErpSimulator(seed=42)
    catalog = build_catalog()

    # --- N2 : prévision ----------------------------------------------------
    forecast_results = {}
    for product in catalog:
        history = sim.sales_history(product, days=180, base_daily_demand=10)
        train = [s for s in history if s.sold_at.date() < date.today() - timedelta(days=30)]
        test_days: dict[date, float] = {}
        for s in history:
            if s.sold_at.date() >= date.today() - timedelta(days=30):
                test_days[s.sold_at.date()] = test_days.get(s.sold_at.date(), 0) + s.quantity.value
        actual_total = sum(test_days.values())
        hist_daily = [s.quantity.value for s in train]

        for model in (NaiveForecaster(), SeasonalNaiveForecaster()):
            f = model.forecast(train, horizon_days=30)
            forecast_results.setdefault(model.name, {"mae": [], "mase": []})
            forecast_results[model.name]["mae"].append(abs(f.expected_quantity - actual_total))
            forecast_results[model.name]["mase"].append(
                mase([f.expected_quantity], [actual_total], hist_daily)
            )

    n2 = {
        name: {
            "MAE_moyen": round(sum(v["mae"]) / len(v["mae"]), 3),
            "MASE_moyen": round(sum(v["mase"]) / len(v["mase"]), 3),
        }
        for name, v in forecast_results.items()
    }

    # --- N3 : modèle bayésien ----------------------------------------------
    model = DiscreteBayesianRiskModel()
    probs, labels = [], []
    rng_ctx = TimeContext(SeasonPeriod.REGULAR, 1.0, 0.4)
    for product in catalog:
        # Vérité terrain simulée : surstock avéré si couverture > 3× la demande
        history = sim.sales_history(product, days=60, base_daily_demand=8)
        demand = sum(s.quantity.value for s in history) / 2  # projection 30 j
        truth = 1 if product.stock_current.value > 3 * max(demand, 1) else 0
        dist = model.evaluate(product.stock_current.value, demand, 30, rng_ctx)
        probs.append(dist.high)
        labels.append(truth)

    n3 = {
        "brier": round(brier(probs, labels), 4),
        "ece": round(ece(probs, labels), 4),
        "prevalence": round(sum(labels) / max(1, len(labels)), 3),
    }

    report = {"N2_forecasting": n2, "N3_bayesian": n3}
    out = ARTIFACTS / "evaluation_report.json"
    out.write_text(json.dumps(report, indent=2, ensure_ascii=False))
    print(json.dumps(report, indent=2, ensure_ascii=False))
    print(f"\nRapport écrit dans {out}")


if __name__ == "__main__":
    main()
