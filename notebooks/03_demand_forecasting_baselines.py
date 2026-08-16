# %% [markdown]
# Prévision — baselines et modèles
#
# Objectif : walk-forward, comparaison L0→L4, MAE/RMSE/sMAPE/MASE, erreurs par segment, sélection argumentée du modèle (N2).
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
from app.infrastructure.forecasting.baselines import NaiveForecaster, SeasonalNaiveForecaster

# %%
# --- Évaluation ---------------------------------------------------------------
# TODO(S2) : exécuter la mesure décrite dans l'objectif.
# Tout résultat chiffré est exporté en JSON :
#   (ARTIFACTS / "03_demand_forecasting_baselines.json").write_text(json.dumps(results, indent=2))

# %% [markdown]
# ## Conclusion et décision
# - Ce qui est retenu :
# - Ce qui est écarté :
# - Pourquoi :
