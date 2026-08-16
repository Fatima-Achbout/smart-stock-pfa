"""Composition root : c'est ICI, et seulement ici, que les adaptateurs concrets
sont câblés aux ports. L'injection de dépendances FastAPI propage tout ça.

Pourquoi centraliser le câblage : l'inversion de dépendance n'a de sens que si
le graphe d'objets est construit en un seul endroit visible et testable.
"""

from __future__ import annotations

from collections.abc import Iterator

from fastapi import Depends
from sqlalchemy.orm import Session

from app.application.registry import AGENTS, FORECASTERS, RISK_MODELS, Registry
from app.application.use_cases import RunStockEvaluation
from app.config import Settings, get_settings
from app.domain.policies import CostBasedDecisionPolicy, CostMatrix
from app.infrastructure.bayesian.discrete_model import DiscreteBayesianRiskModel
from app.infrastructure.context.calendar_context import CalendarContextProvider
from app.infrastructure.forecasting.baselines import SeasonalNaiveForecaster
from app.infrastructure.messaging.outbox import InMemoryEventPublisher
from app.infrastructure.orchestrator.policy_engine import (
    AgentOrchestratorHandler,
    AgentSelectionPolicy,
)
from app.infrastructure.persistence.database import (
    SqlAlchemyUnitOfWork,
    build_session_factory,
)
from app.infrastructure.persistence.repositories import (
    SqlActionRepository,
    SqlEvaluationRepository,
    SqlEventRepository,
    SqlProductRepository,
    SqlSaleRepository,
)

_publisher = InMemoryEventPublisher()


def get_publisher() -> InMemoryEventPublisher:
    return _publisher


def get_session(settings: Settings = Depends(get_settings)) -> Iterator[Session]:
    factory = build_session_factory(settings.database_url)
    session = factory()
    try:
        yield session
    finally:
        session.close()


def build_use_case(session: Session, settings: Settings) -> RunStockEvaluation:
    """Construit le graphe complet : registres (OCP) → adaptateurs → cas d'usage.

    Tous les repositories et l'unit of work partagent la MÊME session :
    une seule transaction par requête, commit atomique.
    """
    forecaster_registry: Registry = Registry(FORECASTERS)
    forecaster_registry.register("seasonal_naive", SeasonalNaiveForecaster)
    forecaster = forecaster_registry.get(settings.forecaster_name)

    risk_registry: Registry = Registry(RISK_MODELS)
    risk_registry.register("discrete_bn", DiscreteBayesianRiskModel)
    try:
        risk_model = risk_registry.get(settings.risk_model_name)
    except RuntimeError:
        risk_model = DiscreteBayesianRiskModel()  # pgmpy absent → repli sûr

    agent_registry: Registry = Registry(AGENTS)
    agents = [agent_registry.get(name) for name in agent_registry.names()]

    policy = CostBasedDecisionPolicy(
        CostMatrix(
            cost_overstock=settings.cost_overstock_unit_ratio,
            cost_action=settings.cost_promo_unit_ratio,
        )
    )
    selection = AgentSelectionPolicy()
    handlers = [
        AgentOrchestratorHandler(et, agents, selection)
        for et in ("SURSTOCK_DETECTED", "LOW_STOCK", "HIGH_DEMAND")
    ]

    return RunStockEvaluation(
        products=SqlProductRepository(session),
        sales=SqlSaleRepository(session),
        evaluations=SqlEvaluationRepository(session),
        events=SqlEventRepository(session),
        actions=SqlActionRepository(session),
        uow=SqlAlchemyUnitOfWork(session),
        forecaster=forecaster,
        risk_model=risk_model,
        policy=policy,
        context=CalendarContextProvider(),
        publisher=_publisher,
        handlers=handlers,
    )


def get_use_case(
    session: Session = Depends(get_session),
    settings: Settings = Depends(get_settings),
) -> RunStockEvaluation:
    return build_use_case(session, settings)
