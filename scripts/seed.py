"""Catalogue de démonstration + seed de la base.

Usage : python scripts/seed.py
"""

from __future__ import annotations

import sys
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.domain.entities import Product
from app.domain.value_objects import Quantity


def build_catalog() -> list[Product]:
    """Catalogue réaliste : produits périssables et non périssables."""
    today = date.today()
    return [
        Product(sku="JUS-ORG-1L", name="Jus d'orange 1L", category="boissons",
                unit_price=12.5, stock_current=Quantity(1000),
                stock_min=Quantity(100), stock_max=Quantity(2000),
                expiration_date=today + timedelta(days=20)),
        Product(sku="LAIT-DEMI-1L", name="Lait demi-écrémé 1L", category="frais",
                unit_price=8.0, stock_current=Quantity(600),
                stock_min=Quantity(150), stock_max=Quantity(900),
                expiration_date=today + timedelta(days=12)),
        Product(sku="PATES-500G", name="Pâtes spaghetti 500g", category="épicerie",
                unit_price=6.5, stock_current=Quantity(300),
                stock_min=Quantity(80), stock_max=Quantity(800),
                expiration_date=None),
        Product(sku="YAOURT-NAT-X8", name="Yaourt nature x8", category="frais",
                unit_price=14.0, stock_current=Quantity(450),
                stock_min=Quantity(60), stock_max=Quantity(500),
                expiration_date=today + timedelta(days=9)),
        Product(sku="RIZ-1KG", name="Riz long grain 1kg", category="épicerie",
                unit_price=11.0, stock_current=Quantity(120),
                stock_min=Quantity(50), stock_max=Quantity(600),
                expiration_date=None),
        Product(sku="EAU-MIN-6X1L", name="Eau minérale 6x1L", category="boissons",
                unit_price=18.0, stock_current=Quantity(800),
                stock_min=Quantity(200), stock_max=Quantity(1500),
                expiration_date=today + timedelta(days=365)),
    ]


def main() -> None:
    from app.config import get_settings
    from app.infrastructure.persistence.database import build_session_factory
    from app.infrastructure.persistence.models import Base
    from app.infrastructure.persistence.repositories import (
        SqlProductRepository,
        SqlSaleRepository,
    )
    from app.infrastructure.simulation.erp_simulator import ErpSimulator

    settings = get_settings()
    factory = build_session_factory(settings.database_url)
    Base.metadata.create_all(factory.kw["bind"])

    session = factory()
    sim = ErpSimulator(seed=42)
    products, sales_repo = SqlProductRepository(session), SqlSaleRepository(session)
    for product in build_catalog():
        products.save(product)
        for sale in sim.sales_history(product, days=180, base_daily_demand=10):
            sales_repo.save(sale)
    session.commit()
    session.close()
    print(f"Base seedée : {len(build_catalog())} produits, 180 jours d'historique.")


if __name__ == "__main__":
    main()
