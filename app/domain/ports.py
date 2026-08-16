"""Ports (interfaces) du domaine — les six points d'extension OCP du système.

Pourquoi des Protocol plutôt que des ABC : structural typing, aucun héritage
imposé aux adaptateurs, et mypy vérifie la conformité statiquement.

Toute extension (nouveau forecaster, nouveau modèle de risque, nouvel agent,
nouvelle politique) se fait en AJOUTANT une classe qui satisfait le protocole
et en l'enregistrant — sans modifier le code existant.
"""

from __future__ import annotations

from datetime import date
from typing import Protocol, Sequence, runtime_checkable

from app.domain.entities import (
    BusinessEvent,
    DemandForecast,
    OrchestratorAction,
    OverstockEvaluation,
    Product,
    Sale,
)
from app.domain.events import DomainEvent
from app.domain.value_objects import RiskDistribution, TimeContext


# ---------------------------------------------------------------- persistence
@runtime_checkable
class ProductRepository(Protocol):
    def get(self, product_id: str) -> Product | None: ...
    def list_all(self) -> list[Product]: ...
    def save(self, product: Product) -> None: ...


@runtime_checkable
class SaleRepository(Protocol):
    def history(self, product_id: str, since: date) -> list[Sale]: ...
    def save(self, sale: Sale) -> None: ...


@runtime_checkable
class EvaluationRepository(Protocol):
    def save(self, evaluation: OverstockEvaluation) -> None: ...
    def list_for_product(self, product_id: str) -> list[OverstockEvaluation]: ...


@runtime_checkable
class EventRepository(Protocol):
    def save_if_new(self, event: BusinessEvent) -> bool:
        """Persiste l'événement si la clé d'idempotence est inconnue.

        Retourne True si l'événement a été inséré, False s'il était déjà connu
        (garantit le traitement exactement-une-fois côté orchestrateur).
        """
        ...


@runtime_checkable
class ActionRepository(Protocol):
    def save(self, action: OrchestratorAction) -> None: ...
    def list_for_event(self, event_id: str) -> list[OrchestratorAction]: ...


@runtime_checkable
class UnitOfWork(Protocol):
    def __enter__(self) -> "UnitOfWork": ...
    def __exit__(self, *exc: object) -> None: ...
    def commit(self) -> None: ...
    def rollback(self) -> None: ...


# ------------------------------------------------------------------- modèles
@runtime_checkable
class Forecaster(Protocol):
    """Port n°1 — prévision de la demande."""

    name: str

    def forecast(self, history: Sequence[Sale], horizon_days: int) -> DemandForecast: ...


@runtime_checkable
class RiskModel(Protocol):
    """Port n°2 — modèle probabiliste de risque de surstock."""

    name: str

    def evaluate(
        self,
        stock_current: int,
        demand_forecast: float,
        days_to_expiration: int | None,
        context: TimeContext,
    ) -> RiskDistribution: ...


@runtime_checkable
class Agent(Protocol):
    """Port n°3 — agent d'action commerciale."""

    name: str
    handles: frozenset  # types d'événements pris en charge

    def can_handle(self, event_type: str) -> bool: ...
    def act(self, event: DomainEvent, context: TimeContext) -> OrchestratorAction: ...


@runtime_checkable
class DecisionPolicy(Protocol):
    """Port n°4 — politique de décision (seuils, matrice de coûts)."""

    name: str

    def decide(self, evaluation: OverstockEvaluation) -> list[DomainEvent]: ...


@runtime_checkable
class EventHandler(Protocol):
    """Port n°5 — handler d'événement côté orchestrateur."""

    event_type: str

    def handle(self, event: DomainEvent, context: TimeContext) -> list: ...


@runtime_checkable
class ContextProvider(Protocol):
    """Port n°6 — fournisseur du contexte temporel/saisonnier."""

    def current(self, today: date | None = None) -> TimeContext: ...


@runtime_checkable
class EventPublisher(Protocol):
    def publish(self, events: Sequence[DomainEvent]) -> None: ...
