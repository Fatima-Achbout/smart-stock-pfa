# %% [markdown]
# Politiques temporelles et sélection d'agents
#
# Objectif : matrice scénario × période × agents attendus, exactitude de sélection, détection d'ambiguïté et de trous de couverture, tests de bord (31/12, 1/1) (N4).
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
from app.infrastructure.context.calendar_context import CalendarContextProvider
from app.infrastructure.orchestrator.policy_engine import AgentSelectionPolicy

# %%
# --- Évaluation ---------------------------------------------------------------
# TODO(S3) : exécuter la mesure décrite dans l'objectif.
# Tout résultat chiffré est exporté en JSON :
#   (ARTIFACTS / "07_seasonal_policy.json").write_text(json.dumps(results, indent=2))

# %% [markdown]
# ## Conclusion et décision
# - Ce qui est retenu :
# - Ce qui est écarté :
# - Pourquoi :
