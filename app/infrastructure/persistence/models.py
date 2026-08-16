"""Modèles ORM — détails d'infrastructure, jamais exposés au domaine.

Le mapping entité domaine ↔ ligne SQL vit dans repositories.py (anti-corruption
layer) : le domaine ne dépend ni de SQLAlchemy ni du schéma relationnel.
"""

from __future__ import annotations

from datetime import date, datetime

from sqlalchemy import Date, DateTime, Float, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    pass


class ProductRow(Base):
    __tablename__ = "products"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    sku: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    name: Mapped[str] = mapped_column(String(255))
    category: Mapped[str] = mapped_column(String(128), index=True)
    unit_price: Mapped[float] = mapped_column(Float)
    stock_current: Mapped[int] = mapped_column(Integer)
    stock_min: Mapped[int] = mapped_column(Integer)
    stock_max: Mapped[int] = mapped_column(Integer)
    expiration_date: Mapped[date | None] = mapped_column(Date, nullable=True)


class SaleRow(Base):
    __tablename__ = "sales"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    product_id: Mapped[str] = mapped_column(ForeignKey("products.id"), index=True)
    quantity: Mapped[int] = mapped_column(Integer)
    unit_price: Mapped[float] = mapped_column(Float)
    sold_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)


class RestockRow(Base):
    __tablename__ = "restocks"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    product_id: Mapped[str] = mapped_column(ForeignKey("products.id"), index=True)
    quantity: Mapped[int] = mapped_column(Integer)
    restocked_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class OverstockEvaluationRow(Base):
    __tablename__ = "overstock_evaluations"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    product_id: Mapped[str] = mapped_column(ForeignKey("products.id"), index=True)
    forecast_id: Mapped[str] = mapped_column(String(64))
    risk_low: Mapped[float] = mapped_column(Float)
    risk_medium: Mapped[float] = mapped_column(Float)
    risk_high: Mapped[float] = mapped_column(Float)
    period: Mapped[str] = mapped_column(String(32))
    stock_current: Mapped[int] = mapped_column(Integer)
    demand_forecast: Mapped[float] = mapped_column(Float)
    days_to_expiration: Mapped[int | None] = mapped_column(Integer, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)


class BusinessEventRow(Base):
    __tablename__ = "business_events"
    __table_args__ = (UniqueConstraint("idempotency_key", name="uq_event_idempotency"),)

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    event_type: Mapped[str] = mapped_column(String(32), index=True)
    product_id: Mapped[str] = mapped_column(String(64), index=True)
    payload: Mapped[str] = mapped_column(Text)  # JSON sérialisé
    idempotency_key: Mapped[str] = mapped_column(String(128))
    occurred_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class OrchestratorActionRow(Base):
    __tablename__ = "orchestrator_actions"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    event_id: Mapped[str] = mapped_column(String(64), index=True)
    agent_name: Mapped[str] = mapped_column(String(64))
    action_type: Mapped[str] = mapped_column(String(64))
    payload: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(16), default="pending")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
