"""Tests des garde-fous de sécurité des agents et du simulateur ERP."""

from app.domain.entities import Product
from app.domain.events import DomainEvent
from app.domain.value_objects import Quantity, SeasonPeriod, TimeContext
from app.infrastructure.agents.base import BaseAgent
from app.infrastructure.agents.offer import OfferGenerationAgent
from app.infrastructure.simulation.erp_simulator import ErpSimulator

CTX = TimeContext(SeasonPeriod.REGULAR, 1.0, 0.4)


def test_discount_never_exceeds_safety_cap():
    agent = OfferGenerationAgent()
    event = DomainEvent("e", "SURSTOCK_DETECTED", "p1", {"overstock_probability": 1.0})
    action = agent.act(event, CTX)
    assert action.payload["discount_rate"] <= 0.50


def test_discount_floor():
    agent = OfferGenerationAgent()
    event = DomainEvent("e", "SURSTOCK_DETECTED", "p1", {"overstock_probability": 0.5})
    action = agent.act(event, CTX)
    assert action.payload["discount_rate"] >= 0.05


def test_banned_marketing_claims_are_sanitized():
    agent = OfferGenerationAgent()
    dirty = "Résultats GARANTI à 100% avec stock illimité"
    clean = agent._sanitize_copy(dirty)
    assert "garanti" not in clean.lower()
    assert "100%" not in clean
    assert "illimit" not in clean.lower()


def test_agent_rejects_event_it_does_not_handle():
    agent = OfferGenerationAgent()
    assert not agent.can_handle("LOW_STOCK")
    assert agent.can_handle("SURSTOCK_DETECTED")


def test_simulator_is_deterministic():
    product = Product(
        sku="A", name="A", category="c", unit_price=10.0,
        stock_current=Quantity(100), stock_min=Quantity(10), stock_max=Quantity(200),
    )
    s1 = ErpSimulator(seed=7).sales_history(product, days=60, base_daily_demand=8)
    s2 = ErpSimulator(seed=7).sales_history(product, days=60, base_daily_demand=8)
    assert [(s.quantity.value, s.sold_at) for s in s1] == [
        (s.quantity.value, s.sold_at) for s in s2
    ]
    assert sum(s.quantity.value for s in s1) > 0


def test_simulator_respects_invariants():
    product = Product(
        sku="B", name="B", category="c", unit_price=5.0,
        stock_current=Quantity(50), stock_min=Quantity(5), stock_max=Quantity(100),
    )
    for sale in ErpSimulator(seed=1).sales_history(product, days=90):
        assert sale.quantity.value >= 0
        assert sale.product_id == product.id
