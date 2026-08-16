"""Événements métier émis par le domaine (pattern outbox côté infrastructure).

Pourquoi des événements typés plutôt que des chaînes : mypy vérifie les
handlers, et l'ajout d'un type d'événement ne modifie aucun code existant —
conformité Open/Closed.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone


@dataclass(frozen=True)
class DomainEvent:
    event_id: str
    event_type: str
    product_id: str
    payload: dict
    occurred_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))


def overstock_detected(event_id: str, product_id: str, probability: float) -> DomainEvent:
    return DomainEvent(
        event_id=event_id,
        event_type="SURSTOCK_DETECTED",
        product_id=product_id,
        payload={"overstock_probability": probability},
    )


def low_stock(event_id: str, product_id: str, coverage_days: float) -> DomainEvent:
    return DomainEvent(
        event_id=event_id,
        event_type="LOW_STOCK",
        product_id=product_id,
        payload={"coverage_days": coverage_days},
    )


def high_demand(event_id: str, product_id: str, demand_ratio: float) -> DomainEvent:
    return DomainEvent(
        event_id=event_id,
        event_type="HIGH_DEMAND",
        product_id=product_id,
        payload={"demand_ratio": demand_ratio},
    )
