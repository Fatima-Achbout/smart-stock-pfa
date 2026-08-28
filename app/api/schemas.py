"""Schémas d'entrée/sortie de l'API — validation stricte Pydantic.

Pourquoi des schémas séparés du domaine : ce qui entre par le réseau n'est pas
du domaine ; tout est validé, borné et typé avant de toucher un cas d'usage.
"""

from __future__ import annotations

from datetime import date

from pydantic import BaseModel, Field, field_validator


class ProductCreate(BaseModel):
    sku: str = Field(min_length=1, max_length=64, pattern=r"^[A-Za-z0-9_\-]+$")
    name: str = Field(min_length=1, max_length=255)
    category: str = Field(min_length=1, max_length=128)
    unit_price: float = Field(ge=0, le=1_000_000)
    stock_current: int = Field(ge=0, le=10_000_000)
    stock_min: int = Field(ge=0, le=10_000_000)
    stock_max: int = Field(ge=0, le=10_000_000)
    expiration_date: date | None = None

    @field_validator("stock_max")
    @classmethod
    def _max_ge_min(cls, v: int, info) -> int:  # type: ignore[no-untyped-def]
        if "stock_min" in info.data and v < info.data["stock_min"]:
            raise ValueError("stock_max doit être >= stock_min")
        return v


class ProductRead(BaseModel):
    id: str
    sku: str
    name: str
    category: str
    unit_price: float
    stock_current: int
    stock_min: int
    stock_max: int
    expiration_date: date | None


class EvaluateRequest(BaseModel):
    horizon_days: int = Field(default=30, ge=1, le=365)


class EvaluationRead(BaseModel):
    evaluation_id: str
    product_id: str
    risk_low: float
    risk_medium: float
    risk_high: float
    overstock_probability: float
    events_emitted: list[str]
    action_ids: list[str]


class ActionRead(BaseModel):
    id: str
    event_id: str
    agent_name: str
    action_type: str
    payload: dict
    status: str
    created_at: str  # ISO 8601


class ErrorResponse(BaseModel):
    detail: str
