"""Application FastAPI : exposition HTTP, sécurité, observabilité.

Démarrage : uvicorn app.api.main:app
"""

from __future__ import annotations

import logging

from fastapi import Depends, FastAPI, HTTPException, Request, status
from fastapi.middleware.cors import CORSMiddleware

from app.api.deps import get_session, get_use_case
from app.api.schemas import (
    ActionRead,
    ErrorResponse,
    EvaluateRequest,
    EvaluationRead,
    ProductCreate,
    ProductRead,
)
from app.api.security import RateLimiter, require_api_key, security_headers_middleware
from app.application.use_cases import ProductNotFoundError, RunStockEvaluation
from app.config import Settings, get_settings
from app.domain.entities import Product
from app.domain.value_objects import Quantity
from app.infrastructure.persistence.database import build_session_factory
from app.infrastructure.persistence.models import Base
from app.infrastructure.persistence.repositories import SqlProductRepository, SqlActionRepository

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
logger = logging.getLogger("smart_stock.api")


class _RateLimitMiddleware:
    """ASGI middleware pur (évite la latence de BaseHTTPMiddleware)."""

    def __init__(self, app: FastAPI, limiter: RateLimiter) -> None:
        self.app = app
        self.limiter = limiter

    async def __call__(self, scope, receive, send):  # type: ignore[no-untyped-def]
        if scope["type"] == "http":
            headers = {k.decode(): v.decode() for k, v in scope.get("headers", [])}
            client = headers.get("x-api-key") or (
                scope.get("client", ("unknown", 0))[0]
            )
            if not self.limiter.check(client):
                from starlette.responses import JSONResponse

                response = JSONResponse({"detail": "Trop de requêtes"}, status_code=429)
                await response(scope, receive, send)
                return
        await self.app(scope, receive, send)


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or get_settings()
    app = FastAPI(
        title="Smart-Stock-AI",
        version="1.0.0",
        docs_url="/docs" if settings.environment != "production" else None,
        redoc_url=None,
        openapi_url="/openapi.json" if settings.environment != "production" else None,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.allowed_origins,
        allow_methods=["GET", "POST"],
        allow_headers=["X-API-Key", "Content-Type"],
    )
    app.middleware("http")(security_headers_middleware)
    limiter = RateLimiter(settings.rate_limit_per_minute)
    app.add_middleware(_RateLimitMiddleware, limiter=limiter)  # type: ignore[arg-type]

    @app.on_event("startup")
    def _startup() -> None:
        factory = build_session_factory(settings.database_url)
        Base.metadata.create_all(factory.kw["bind"])
        logger.info("startup environment=%s", settings.environment)

    @app.get("/health", tags=["ops"])
    def health() -> dict:
        return {"status": "ok", "version": "1.0.0"}

    @app.post(
        "/products",
        response_model=ProductRead,
        status_code=status.HTTP_201_CREATED,
        responses={401: {"model": ErrorResponse}},
        tags=["products"],
    )
    def create_product(
        body: ProductCreate,
        _key: str = Depends(require_api_key),
        session=Depends(get_session),
    ) -> ProductRead:
        repo = SqlProductRepository(session)
        product = Product(
            sku=body.sku, name=body.name, category=body.category,
            unit_price=body.unit_price,
            stock_current=Quantity(body.stock_current),
            stock_min=Quantity(body.stock_min), stock_max=Quantity(body.stock_max),
            expiration_date=body.expiration_date,
        )
        repo.save(product)
        session.commit()
        return ProductRead(
            id=product.id, sku=product.sku, name=product.name, category=product.category,
            unit_price=product.unit_price, stock_current=product.stock_current.value,
            stock_min=product.stock_min.value, stock_max=product.stock_max.value,
            expiration_date=product.expiration_date,
        )

    @app.get("/products", response_model=list[ProductRead], tags=["products"])
    def list_products(
        _key: str = Depends(require_api_key),
        session=Depends(get_session),
    ) -> list[ProductRead]:
        return [
            ProductRead(
                id=p.id, sku=p.sku, name=p.name, category=p.category,
                unit_price=p.unit_price, stock_current=p.stock_current.value,
                stock_min=p.stock_min.value, stock_max=p.stock_max.value,
                expiration_date=p.expiration_date,
            )
            for p in SqlProductRepository(session).list_all()
        ]

    @app.post(
        "/products/{product_id}/evaluate",
        response_model=EvaluationRead,
        responses={401: {"model": ErrorResponse}, 404: {"model": ErrorResponse}},
        tags=["evaluations"],
    )
    def evaluate(
        product_id: str,
        body: EvaluateRequest,
        _key: str = Depends(require_api_key),
        use_case: RunStockEvaluation = Depends(get_use_case),
    ) -> EvaluationRead:
        try:
            evaluation, events, action_ids = use_case.execute(product_id, body.horizon_days)
        except ProductNotFoundError:
            raise HTTPException(status_code=404, detail="Produit introuvable") from None
        return EvaluationRead(
            evaluation_id=evaluation.id,
            product_id=product_id,
            risk_low=round(evaluation.risk.low, 4),
            risk_medium=round(evaluation.risk.medium, 4),
            risk_high=round(evaluation.risk.high, 4),
            overstock_probability=round(evaluation.overstock_probability, 4),
            events_emitted=[e.event_type for e in events],
            action_ids=action_ids,
        )

    @app.get(
        "/actions/{action_id}",
        response_model=ActionRead,
        responses={401: {"model": ErrorResponse}, 404: {"model": ErrorResponse}},
        tags=["actions"],
    )
    def get_action(
        action_id: str,
        _key: str = Depends(require_api_key),
        session=Depends(get_session),
    ) -> ActionRead:
        repo = SqlActionRepository(session)
        # list_for_event ne convient pas ici — on cherche par ID d'action directement
        from app.infrastructure.persistence import models as m
        from sqlalchemy import select
        import json

        row = session.scalars(
            select(m.OrchestratorActionRow).where(m.OrchestratorActionRow.id == action_id)
        ).first()
        if row is None:
            raise HTTPException(status_code=404, detail="Action introuvable") from None
        return ActionRead(
            id=row.id,
            event_id=row.event_id,
            agent_name=row.agent_name,
            action_type=row.action_type,
            payload=json.loads(row.payload),
            status=row.status,
            created_at=row.created_at.isoformat(),
        )

    @app.exception_handler(Exception)
    async def _unhandled(request: Request, exc: Exception):  # type: ignore[no-untyped-def]
        logger.exception("unhandled_error path=%s", request.url.path)
        from starlette.responses import JSONResponse

        # Jamais de détail interne au client (fuite d'information)
        return JSONResponse({"detail": "Erreur interne"}, status_code=500)

    return app


app = create_app()
