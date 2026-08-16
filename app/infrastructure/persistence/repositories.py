"""Repositories SQLAlchemy : anti-corruption layer domaine ↔ ORM.

Toutes les requêtes utilisent l'API paramétrée de SQLAlchemy — aucune
concaténation de chaînes, aucune injection SQL possible.
"""

from __future__ import annotations

import json
from datetime import date, datetime, timezone

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.domain.entities import (
    BusinessEvent,
    OrchestratorAction,
    OverstockEvaluation,
    Product,
    Sale,
)
from app.domain.value_objects import Quantity, RiskDistribution, TimeContext
from app.domain.value_objects import SeasonPeriod
from app.infrastructure.persistence import models as m


class SqlProductRepository:
    def __init__(self, session: Session) -> None:
        self._s = session

    def get(self, product_id: str) -> Product | None:
        row = self._s.get(m.ProductRow, product_id)
        return self._to_domain(row) if row else None

    def list_all(self) -> list[Product]:
        rows = self._s.scalars(select(m.ProductRow).order_by(m.ProductRow.sku)).all()
        return [self._to_domain(r) for r in rows]

    def save(self, product: Product) -> None:
        row = self._s.get(m.ProductRow, product.id)
        if row is None:
            row = m.ProductRow(id=product.id, sku=product.sku, name=product.name,
                               category=product.category, unit_price=product.unit_price,
                               stock_current=product.stock_current.value,
                               stock_min=product.stock_min.value,
                               stock_max=product.stock_max.value,
                               expiration_date=product.expiration_date)
            self._s.add(row)
        else:
            row.name = product.name
            row.category = product.category
            row.unit_price = product.unit_price
            row.stock_current = product.stock_current.value
            row.stock_min = product.stock_min.value
            row.stock_max = product.stock_max.value
            row.expiration_date = product.expiration_date

    @staticmethod
    def _to_domain(row: m.ProductRow) -> Product:
        return Product(
            id=row.id, sku=row.sku, name=row.name, category=row.category,
            unit_price=row.unit_price,
            stock_current=Quantity(row.stock_current),
            stock_min=Quantity(row.stock_min),
            stock_max=Quantity(row.stock_max),
            expiration_date=row.expiration_date,
        )


class SqlSaleRepository:
    def __init__(self, session: Session) -> None:
        self._s = session

    def history(self, product_id: str, since: date) -> list[Sale]:
        since_dt = datetime(since.year, since.month, since.day, tzinfo=timezone.utc)
        rows = self._s.scalars(
            select(m.SaleRow)
            .where(m.SaleRow.product_id == product_id, m.SaleRow.sold_at >= since_dt)
            .order_by(m.SaleRow.sold_at)
        ).all()
        return [Sale(id=r.id, product_id=r.product_id, quantity=Quantity(r.quantity),
                     unit_price=r.unit_price, sold_at=r.sold_at) for r in rows]

    def save(self, sale: Sale) -> None:
        self._s.add(m.SaleRow(id=sale.id, product_id=sale.product_id,
                              quantity=sale.quantity.value, unit_price=sale.unit_price,
                              sold_at=sale.sold_at))


class SqlEvaluationRepository:
    def __init__(self, session: Session) -> None:
        self._s = session

    def save(self, ev: OverstockEvaluation) -> None:
        self._s.add(m.OverstockEvaluationRow(
            id=ev.id, product_id=ev.product_id, forecast_id=ev.forecast_id,
            risk_low=ev.risk.low, risk_medium=ev.risk.medium, risk_high=ev.risk.high,
            period=ev.context.period.value, stock_current=ev.stock_current,
            demand_forecast=ev.demand_forecast, days_to_expiration=ev.days_to_expiration,
            created_at=ev.created_at,
        ))

    def list_for_product(self, product_id: str) -> list[OverstockEvaluation]:
        rows = self._s.scalars(
            select(m.OverstockEvaluationRow)
            .where(m.OverstockEvaluationRow.product_id == product_id)
            .order_by(m.OverstockEvaluationRow.created_at.desc())
        ).all()
        return [self._to_domain(r) for r in rows]

    @staticmethod
    def _to_domain(r: m.OverstockEvaluationRow) -> OverstockEvaluation:
        return OverstockEvaluation(
            id=r.id, product_id=r.product_id, forecast_id=r.forecast_id,
            risk=RiskDistribution(low=r.risk_low, medium=r.risk_medium, high=r.risk_high),
            context=TimeContext(period=SeasonPeriod(r.period), demand_multiplier=1.0,
                                marketing_priority=0.4),
            stock_current=r.stock_current, demand_forecast=r.demand_forecast,
            days_to_expiration=r.days_to_expiration, created_at=r.created_at,
        )


class SqlEventRepository:
    def __init__(self, session: Session) -> None:
        self._s = session

    def save_if_new(self, event: BusinessEvent) -> bool:
        row = m.BusinessEventRow(
            id=event.id, event_type=event.event_type, product_id=event.product_id,
            payload=json.dumps(event.payload, default=str),
            idempotency_key=event.idempotency_key, occurred_at=event.occurred_at,
        )
        self._s.add(row)
        try:
            self._s.flush()
            return True
        except IntegrityError:
            self._s.rollback()
            return False


class SqlActionRepository:
    def __init__(self, session: Session) -> None:
        self._s = session

    def save(self, action: OrchestratorAction) -> None:
        self._s.add(m.OrchestratorActionRow(
            id=action.id, event_id=action.event_id, agent_name=action.agent_name,
            action_type=action.action_type, payload=json.dumps(action.payload, default=str),
            status=action.status, created_at=action.created_at,
        ))

    def list_for_event(self, event_id: str) -> list[OrchestratorAction]:
        rows = self._s.scalars(
            select(m.OrchestratorActionRow)
            .where(m.OrchestratorActionRow.event_id == event_id)
        ).all()
        return [OrchestratorAction(
            id=r.id, event_id=r.event_id, agent_name=r.agent_name,
            action_type=r.action_type, payload=json.loads(r.payload),
            status=r.status, created_at=r.created_at,
        ) for r in rows]
