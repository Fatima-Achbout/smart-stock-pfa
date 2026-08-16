# Smart-Stock-AI

Détection probabiliste du surstock et orchestration automatique des actions
commerciales par **réseau bayésien** et **système multi-agents**, avec
adaptation au contexte temporel (Nouvel An → marketing prioritaire, etc.).

Auteure : **Fatima Achbout** — Plan d'ingénierie : `Smart-Stock-AI_Plan_Ingenierie.pdf`.

## Démarrage rapide

```bash
cp .env.example .env          # définir SSA_API_KEY (obligatoire en production)
docker compose up --build     # API sur :8000, dashboard sur :8501
# ou en local :
pip install -e ".[dev]"
python scripts/seed.py        # catalogue + 180 jours d'historique simulé
uvicorn app.api.main:app --reload
streamlit run app/dashboard/app.py
```

## Tests et qualité

```bash
make test        # pytest + couverture (seuil CI : 85 % sur domaine+application)
make lint        # ruff + mypy strict + bandit
make audit       # pip-audit (vulnérabilités des dépendances)
make eval        # harnais d'évaluation → artifacts/eval/evaluation_report.json
```

## Architecture (hexagonale, OCP)

```
app/
├── domain/          # cœur pur — aucune dépendance externe
│   ├── entities.py      # Product, Sale, Restock, DemandForecast, …
│   ├── value_objects.py # Quantity, RiskDistribution, TimeContext
│   ├── events.py        # SURSTOCK_DETECTED, LOW_STOCK, HIGH_DEMAND
│   ├── ports.py         # 6 ports : Forecaster, RiskModel, Agent,
│   │                    #   DecisionPolicy, EventHandler, ContextProvider
│   └── policies.py      # seuil dérivé de la matrice de coûts
├── application/     # cas d'usage + registre de plugins (entry points)
├── infrastructure/  # adaptateurs : SQLAlchemy, forecasters, bayésien,
│                    #   agents, orchestrateur, contexte calendrier, outbox
├── api/             # FastAPI : clé API, rate limiting, en-têtes de sécurité
└── dashboard/       # Streamlit (lecture seule via l'API)
```

**Extension sans modification (Open/Closed)** : ajouter un forecaster, un
modèle de risque ou un agent = créer une classe conforme au protocole et la
déclarer dans `pyproject.toml` (`[project.entry-points]`). Aucun `if/elif`
sur les types n'existe dans le code — les tests `test_ocp_registry.py` en
sont la preuve exécutable.

## Sécurité

- Authentification par clé API (`X-API-Key`), comparaison à temps constant.
- Rate limiting par client (120 req/min par défaut).
- Validation stricte de toute entrée (Pydantic v2, regex SKU, bornes).
- Requêtes 100 % paramétrées (SQLAlchemy) — injection SQL impossible.
- En-têtes `nosniff` / `DENY` / `no-store` ; docs OpenAPI désactivées en prod.
- Secrets uniquement par variables d'environnement ; fail-fast au démarrage
  si la clé de développement est utilisée en production.
- Conteneur non-root, image slim, dépendances épinglées, `bandit` + `pip-audit` en CI.

## Évaluation

Dix notebooks (`notebooks/01…10`, format jupytext) couvrent les six niveaux
du plan : invariants, prévision (MASE < 0.85), modèle bayésien (Brier < 0.12,
ECE < 0.08), décision économique (coût évité > 25 %), agents (ancrage factuel
100 %), système (p95 < 500 ms). Le harnais `scripts/run_evaluation.py`
produit le rapport JSON consolidé.
