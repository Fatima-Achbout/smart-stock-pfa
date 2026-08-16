"""Générateur des 10 notebooks d'évaluation (format jupytext percent).

Usage : python scripts/make_notebooks.py  → notebooks/01_*.py … 10_*.py
"""

from pathlib import Path

HEADER = '''# %% [markdown]
# {title}
#
# Objectif : {goal}
#
# Conventions (plan §13) : graine fixe, aucune logique métier ici — tout appelle
# `app/`. Ce notebook mesure, il n'implémente pas. Il se termine par une cellule
# « Conclusion et décision ». Sorties figées dans `artifacts/eval/`.

# %%
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path.cwd()))
SEED = 42
ARTIFACTS = Path("artifacts/eval")
ARTIFACTS.mkdir(parents=True, exist_ok=True)
'''

BODY = '''
# %%
# --- Chargement via le code applicatif (jamais de réimplémentation) ----------
{imports}

# %%
# --- Évaluation ---------------------------------------------------------------
# TODO(S{week}) : exécuter la mesure décrite dans l'objectif.
# Tout résultat chiffré est exporté en JSON :
#   (ARTIFACTS / "{slug}.json").write_text(json.dumps(results, indent=2))

# %% [markdown]
# ## Conclusion et décision
# - Ce qui est retenu :
# - Ce qui est écarté :
# - Pourquoi :
'''

NOTEBOOKS = [
    ("01_erp_simulation_eda", "Validation du simulateur ERP",
     "distributions, saisonnalité, autocorrélation, invariants de stock ; "
     "taux de rupture et de surstock ; validation du réalisme du flux (N1).",
     "from scripts.seed import build_catalog\nfrom app.infrastructure.simulation.erp_simulator import ErpSimulator", 1),
    ("02_data_quality_validation", "EDA et construction de la vérité terrain",
     "définition opérationnelle du surstock à H+60, distribution des étiquettes, "
     "déséquilibre des classes, analyse par catégorie (N1).",
     "from scripts.seed import build_catalog", 1),
    ("03_demand_forecasting_baselines", "Prévision — baselines et modèles",
     "walk-forward, comparaison L0→L4, MAE/RMSE/sMAPE/MASE, erreurs par segment, "
     "sélection argumentée du modèle (N2).",
     "from app.infrastructure.forecasting.baselines import NaiveForecaster, SeasonalNaiveForecaster", 2),
    ("04_forecast_uncertainty", "Incertitude de prévision",
     "régression quantile, perte pinball, couverture des intervalles, propagation "
     "de l'incertitude vers le réseau bayésien (N2).",
     "from app.infrastructure.forecasting.sklearn_forecaster import RidgeForecaster", 2),
    ("05_bayesian_structure", "Réseau bayésien — structure et discrétisation",
     "structure experte vs Hill-Climbing/BIC, comparaison de schémas de "
     "discrétisation, sensibilité aux seuils, inspection des CPT (N3).",
     "from app.infrastructure.bayesian.discrete_model import DiscreteBayesianRiskModel", 3),
    ("06_bayesian_calibration", "Performance et calibration du modèle de risque",
     "Brier, log-loss, ROC-AUC, PR-AUC, courbe de fiabilité, ECE avant/après "
     "calibration isotonique, matrice de confusion, cas d'erreur commentés (N3).",
     "from app.infrastructure.bayesian.pgmpy_model import PgmpyRiskModel", 3),
    ("07_seasonal_policy", "Politiques temporelles et sélection d'agents",
     "matrice scénario × période × agents attendus, exactitude de sélection, "
     "détection d'ambiguïté et de trous de couverture, tests de bord (31/12, 1/1) (N4).",
     "from app.infrastructure.context.calendar_context import CalendarContextProvider\n"
     "from app.infrastructure.orchestrator.policy_engine import AgentSelectionPolicy", 3),
    ("08_agent_evaluation", "Évaluation des agents génératifs",
     "40 scénarios figés, grille 5 critères (juge LLM + revue humaine sur 20 %), "
     "accord inter-juges, conformité de schéma, coût et latence (N5).",
     "from app.infrastructure.agents.marketing import MarketingAgent", 4),
    ("09_backtest_ablation", "Backtesting économique et ablation",
     "six mois rejoués, quatre régimes comparés, coût évité, courbe seuil/coût, "
     "ablation par composant, intervalles par bootstrap (N4).",
     "from scripts.run_evaluation import mase, brier, ece", 4),
    ("10_system_evaluation", "Performance système et fiches modèles",
     "latences par étape, débit, profilage, model cards de la prévision et du "
     "réseau bayésien, synthèse de tous les seuils atteints/manqués (N6).",
     "import time", 4),
]


def main() -> None:
    out = Path(__file__).resolve().parent.parent / "notebooks"
    out.mkdir(exist_ok=True)
    for slug, title, goal, imports, week in NOTEBOOKS:
        content = HEADER.format(title=title, goal=goal)
        content += BODY.format(imports=imports, slug=slug, week=week)
        path = out / f"{slug}.py"
        path.write_text(content, encoding="utf-8")
        print(f"écrit : {path}")


if __name__ == "__main__":
    main()
