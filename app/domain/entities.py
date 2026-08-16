"""Entités du domaine : Product, Sale, Restock, DemandForecast,
OverstockEvaluation, BusinessEvent, OrchestratorAction.

Pourquoi des dataclasses pures (pas d'ORM ici) : le domaine reste testable
sans base de données ; la persistance est un détail d'infrastructure.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import date, datetime, timezone

from app.domain.value_objects import Quantity, RiskDistribution, RiskLevel, TimeContext


def _new_id() -> str:
    return uuid.uuid4().hex


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


@dataclass
class Product:
    sku: str
    name: str
    category: str
    unit_price: float
    stock_current: Quantity
    stock_min: Quantity
    stock_max: Quantity
    expiration_date: date | None = None
    id: str = field(default_factory=_new_id)

    def __post_init__(self) -> None:
        if self.unit_price < 0:
            raise ValueError("Le prix unitaire ne peut pas être négatif")
        if self.stock_min.value > self.stock_max.value:
            raise ValueError("stock_min doit être <= stock_max")
        if not self.sku or not self.sku.strip():
            raise ValueError("Le SKU est obligatoire")

    def days_until_expiration(self, today: date) -> int | None:
        if self.expiration_date is None:
            return None
        return (self.expiration_date - today).days

    def coverage_days(self, daily_demand: float) -> float:
        """Nombre de jours que le stock actuel peut couvrir à la demande donnée."""
        if daily_demand <= 0:
            return float("inf")
        return self.stock_current.value / daily_demand


@dataclass
class Sale:
    product_id: str
    quantity: Quantity
    unit_price: float
    sold_at: datetime
    id: str = field(default_factory=_new_id)


@dataclass
class Restock:
    product_id: str
    quantity: Quantity
    restocked_at: datetime
    id: str = field(default_factory=_new_id)


@dataclass
class DemandForecast:
    product_id: str
    horizon_days: int
    expected_quantity: float
    interval_low: float
    interval_high: float
    model_name: str
    created_at: datetime = field(default_factory=_utcnow)
    id: str = field(default_factory=_new_id)

    def __post_init__(self) -> None:
        if self.horizon_days <= 0:
            raise ValueError("horizon_days doit être > 0")
        if self.interval_low > self.interval_high:
            raise ValueError("interval_low doit être <= interval_high")


@dataclass
class OverstockEvaluation:
    product_id: str
    forecast_id: str
    risk: RiskDistribution
    context: TimeContext
    stock_current: int
    demand_forecast: float
    days_to_expiration: int | None
    created_at: datetime = field(default_factory=_utcnow)
    id: str = field(default_factory=_new_id)

    @property
    def overstock_probability(self) -> float:
        return self.risk.probability_of(RiskLevel.HIGH)


class EventType:
    OVERSTOCK_DETECTED = "SURSTOCK_DETECTED"
    LOW_STOCK = "LOW_STOCK"
    HIGH_DEMAND = "HIGH_DEMAND"


@dataclass
class BusinessEvent:
    event_type: str
    product_id: str
    payload: dict
    idempotency_key: str
    occurred_at: datetime = field(default_factory=_utcnow)
    id: str = field(default_factory=_new_id)


class ActionStatus:
    PENDING = "pending"
    EXECUTED = "executed"
    REJECTED = "rejected"


@dataclass
class OrchestratorAction:
    event_id: str
    agent_name: str
    action_type: str
    payload: dict
    status: str = ActionStatus.PENDING
    created_at: datetime = field(default_factory=_utcnow)
    id: str = field(default_factory=_new_id)
