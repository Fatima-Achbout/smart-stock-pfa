# %% [markdown]
# Performance et calibration du modèle de risque
#
# Objectif : Brier, log-loss, ROC-AUC, PR-AUC, courbe de fiabilité, ECE avant/après calibration isotonique, matrice de confusion, cas d'erreur commentés (N3).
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
from app.infrastructure.bayesian.pgmpy_model import PgmpyRiskModel

# %%
# --- Évaluation ---------------------------------------------------------------
# TODO(S3) : exécuter la mesure décrite dans l'objectif.
# Tout résultat chiffré est exporté en JSON :
#   (ARTIFACTS / "06_bayesian_calibration.json").write_text(json.dumps(results, indent=2))

# %% [markdown]
# ## Conclusion et décision
# - Ce qui est retenu :
# - Ce qui est écarté :
# - Pourquoi :
