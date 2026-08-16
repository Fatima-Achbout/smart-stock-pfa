# %% [markdown]
# Incertitude de prévision
#
# Objectif : régression quantile, perte pinball, couverture des intervalles, propagation de l'incertitude vers le réseau bayésien (N2).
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

# %%
# --- Chargement via le code applicatif (jamais de réimplémentation) ----------
from app.infrastructure.forecasting.sklearn_forecaster import RidgeForecaster

# %%
# --- Évaluation ---------------------------------------------------------------
# TODO(S2) : exécuter la mesure décrite dans l'objectif.
# Tout résultat chiffré est exporté en JSON :
#   (ARTIFACTS / "04_forecast_uncertainty.json").write_text(json.dumps(results, indent=2))

# %% [markdown]
# ## Conclusion et décision
# - Ce qui est retenu :
# - Ce qui est écarté :
# - Pourquoi :
