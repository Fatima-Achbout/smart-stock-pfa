# %% [markdown]
# EDA et construction de la vérité terrain
#
# Objectif : définition opérationnelle du surstock à H+60, distribution des étiquettes, déséquilibre des classes, analyse par catégorie (N1).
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
from scripts.seed import build_catalog

# %%
# --- Évaluation ---------------------------------------------------------------
# TODO(S1) : exécuter la mesure décrite dans l'objectif.
# Tout résultat chiffré est exporté en JSON :
#   (ARTIFACTS / "02_data_quality_validation.json").write_text(json.dumps(results, indent=2))

# %% [markdown]
# ## Conclusion et décision
# - Ce qui est retenu :
# - Ce qui est écarté :
# - Pourquoi :
