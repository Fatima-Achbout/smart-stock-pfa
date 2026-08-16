"""DTOs de la couche application (frontières des cas d'usage)."""

from __future__ import annotations

from pydantic import BaseModel, Field


class EvaluationRequest(BaseModel):
    product_id: str = Field(min_length=1, max_length=64)
    horizon_days: int = Field(default=30, ge=1, le=365)


class EvaluationResponse(BaseModel):
    evaluation_id: str
    product_id: str
    risk_low: float
    risk_medium: float
    risk_high: float
    overstock_probability: float
    events_emitted: list[str]
    actions: list[str]
