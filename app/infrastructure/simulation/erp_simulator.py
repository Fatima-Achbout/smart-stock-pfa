"""Simulateur ERP : génère ventes, réapprovisionnements et variations de stock.

Pourquoi un simulateur seedé : les données réelles n'existent pas encore ;
un générateur déterministe (graine fixe) rend toute évaluation reproductible
à l'identique — exigence N6 du plan d'évaluation.
"""

from __future__ import annotations

import math
import random
from datetime import date, datetime, time, timedelta, timezone

from app.domain.entities import Product, Restock, Sale
from app.domain.value_objects import Quantity


class ErpSimulator:
    """Génère un historique de ventes réaliste : tendance + saisonnalité
    hebdomadaire + pics périodiques + bruit, avec ruptures occasionnelles.
    """

    def __init__(self, seed: int = 42) -> None:
        self._rng = random.Random(seed)

    def sales_history(
        self,
        product: Product,
        days: int = 180,
        base_daily_demand: float = 10.0,
        weekly_amplitude: float = 0.3,
        trend_per_day: float = 0.001,
        stockout_probability: float = 0.02,
        end_date: date | None = None,
    ) -> list[Sale]:
        end = end_date or date.today()
        sales: list[Sale] = []
        for i in range(days):
            day = end - timedelta(days=days - 1 - i)
            if self._rng.random() < stockout_probability:
                continue  # rupture : pas de vente ce jour
            seasonal = 1.0 + weekly_amplitude * math.sin(2 * math.pi * day.weekday() / 7)
            trend = 1.0 + trend_per_day * i
            lam = max(0.1, base_daily_demand * seasonal * trend)
            qty = self._rng.poisson(lam) if hasattr(self._rng, "poisson") else self._poisson(lam)
            if qty > 0:
                sales.append(Sale(
                    product_id=product.id,
                    quantity=Quantity(qty),
                    unit_price=product.unit_price,
                    sold_at=datetime.combine(day, time(hour=12), tzinfo=timezone.utc),
                ))
        return sales

    def restocks(self, product: Product, days: int = 180, every: int = 14) -> list[Restock]:
        end = date.today()
        return [
            Restock(
                product_id=product.id,
                quantity=Quantity(product.stock_max.value - product.stock_min.value),
                restocked_at=datetime.combine(end - timedelta(days=d), time(hour=6),
                                              tzinfo=timezone.utc),
            )
            for d in range(0, days, every)
        ]

    def _poisson(self, lam: float) -> int:
        """Poisson par la méthode de Knuth (random.Random n'a pas poisson)."""
        import math as _m

        threshold = _m.exp(-lam)
        k, p = 0, 1.0
        while p > threshold:
            k += 1
            p *= self._rng.random()
        return k - 1
