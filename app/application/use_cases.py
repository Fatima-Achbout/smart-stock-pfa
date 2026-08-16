"""Cas d'usage : orchestration du pipeline stock → prévision → risque → événements → actions.

Chaque cas d'usage ne connaît que les ports du domaine : les implémentations
(PostgreSQL, pgmpy, LLM…) sont injectées. C'est ce qui rend le cœur testable
et remplaçable sans modification.
"""

from __future__ import annotations

from datetime import date, timedelta

from app.domain.entities import BusinessEvent, EventType, OverstockEvaluation
from app.domain.events import DomainEvent
from app.domain.ports import (
    ActionRepository,
    ContextProvider,
    DecisionPolicy,
    EvaluationRepository,
    EventHandler,
    EventPublisher,
    EventRepository,
    Forecaster,
    ProductRepository,
    RiskModel,
    SaleRepository,
    UnitOfWork,
)


class ProductNotFoundError(Exception):
    pass


class RunStockEvaluation:
    """Évalue un produit : prévision → risque bayésien → décision → événements.

    Les handlers sont résolus par type d'événement via une table
    (pas de if/elif) — ajouter un handler suffit pour gérer un nouvel événement.
    """

    def __init__(
        self,
        products: ProductRepository,
        sales: SaleRepository,
        evaluations: EvaluationRepository,
        events: EventRepository,
        actions: ActionRepository,
        uow: UnitOfWork,
        forecaster: Forecaster,
        risk_model: RiskModel,
        policy: DecisionPolicy,
        context: ContextProvider,
        publisher: EventPublisher,
        handlers: list[EventHandler],
        history_days: int = 180,
    ) -> None:
        self._products = products
        self._sales = sales
        self._evaluations = evaluations
        self._events = events
        self._actions = actions
        self._uow = uow
        self._forecaster = forecaster
        self._risk_model = risk_model
        self._policy = policy
        self._context = context
        self._publisher = publisher
        self._handlers = {h.event_type: h for h in handlers}
        self._history_days = history_days

    def execute(
        self, product_id: str, horizon_days: int = 30
    ) -> tuple["OverstockEvaluation", list[DomainEvent], list[str]]:
        ctx = self._context.current()
        with self._uow:
            product = self._products.get(product_id)
            if product is None:
                raise ProductNotFoundError(product_id)

            history = self._sales.history(product_id, date.today() - timedelta(days=self._history_days))
            forecast = self._forecaster.forecast(history, horizon_days)

            evaluation = self._build_evaluation(product_id, product.stock_current.value,
                                                product.days_until_expiration(date.today()),
                                                forecast.expected_quantity, ctx, forecast)
            self._evaluations.save(evaluation)

            emitted: list[DomainEvent] = []
            action_ids: list[str] = []
            for event in self._policy.decide(evaluation):
                be = BusinessEvent(
                    event_type=event.event_type,
                    product_id=event.product_id,
                    payload=event.payload,
                    idempotency_key=f"{event.event_id}:{event.event_type}",
                )
                if self._events.save_if_new(be):  # idempotence : jamais deux fois
                    emitted.append(event)
                    handler = self._handlers.get(event.event_type)
                    if handler is not None:
                        for action in handler.handle(event, ctx):
                            self._actions.save(action)
                            action_ids.append(action.id)

            self._uow.commit()
        self._publisher.publish(emitted)
        return evaluation, emitted, action_ids

    def _build_evaluation(self, product_id, stock, days_to_exp, expected, ctx, forecast):
        risk = self._risk_model.evaluate(
            stock_current=stock,
            demand_forecast=expected,
            days_to_expiration=days_to_exp,
            context=ctx,
        )
        return OverstockEvaluation(
            product_id=product_id,
            forecast_id=forecast.id,
            risk=risk,
            context=ctx,
            stock_current=stock,
            demand_forecast=expected,
            days_to_expiration=days_to_exp,
        )


class HandleBusinessEvent:
    """Rejoue un événement persisté (rejeu déterministe après incident)."""

    def __init__(self, handlers: list[EventHandler], context: ContextProvider) -> None:
        self._handlers = {h.event_type: h for h in handlers}
        self._context = context

    def execute(self, event: DomainEvent) -> list:
        handler = self._handlers.get(event.event_type)
        if handler is None:
            return []
        return handler.handle(event, self._context.current())


SUPPORTED_EVENT_TYPES = frozenset(
    {EventType.OVERSTOCK_DETECTED, EventType.LOW_STOCK, EventType.HIGH_DEMAND}
)
