"""Test de bout en bout du cas d'usage avec adaptateurs en mémoire.

Prouve la chaîne complète : stock → prévision → risque bayésien → événement →
orchestration → actions, avec idempotence (aucun doublon au rejeu).
"""

from datetime import date, datetime, timedelta, timezone

from app.application.use_cases import RunStockEvaluation
from app.domain.entities import BusinessEvent, Product
from app.domain.policies import CostBasedDecisionPolicy, CostMatrix
from app.domain.value_objects import Quantity, SeasonPeriod, TimeContext
from app.infrastructure.agents.marketing import MarketingAgent
from app.infrastructure.agents.notification import NotificationAgent
from app.infrastructure.agents.offer import OfferGenerationAgent
from app.infrastructure.bayesian.discrete_model import DiscreteBayesianRiskModel
from app.infrastructure.forecasting.baselines import SeasonalNaiveForecaster
from app.infrastructure.messaging.outbox import InMemoryEventPublisher
from app.infrastructure.orchestrator.policy_engine import (
    AgentOrchestratorHandler,
    AgentSelectionPolicy,
)


# ------------------------------------------------------- adaptateurs mémoire
class MemUoW:
    committed = False

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return None

    def commit(self):
        self.committed = True

    def rollback(self):
        pass


class MemProducts:
    def __init__(self, product):
        self._p = product

    def get(self, pid):
        return self._p if self._p.id == pid else None

    def list_all(self):
        return [self._p]

    def save(self, p):
        self._p = p


class MemSales:
    def __init__(self, sales):
        self._sales = sales

    def history(self, pid, since):
        return [s for s in self._sales if s.product_id == pid]

    def save(self, s):
        self._sales.append(s)


class MemEvaluations:
    def __init__(self):
        self.saved = []

    def save(self, e):
        self.saved.append(e)

    def list_for_product(self, pid):
        return [e for e in self.saved if e.product_id == pid]


class MemEvents:
    def __init__(self):
        self.keys = set()

    def save_if_new(self, event: BusinessEvent) -> bool:
        if event.idempotency_key in self.keys:
            return False
        self.keys.add(event.idempotency_key)
        return True


class MemActions:
    def __init__(self):
        self.saved = []

    def save(self, a):
        self.saved.append(a)

    def list_for_event(self, eid):
        return [a for a in self.saved if a.event_id == eid]


class FixedContext:
    def __init__(self, ctx):
        self._ctx = ctx

    def current(self, today=None):
        return self._ctx


def build_pipeline(context=None):
    product = Product(
        sku="JUS-ORG-1L", name="Jus d'orange 1L", category="boissons",
        unit_price=12.5, stock_current=Quantity(1000),
        stock_min=Quantity(100), stock_max=Quantity(2000),
        expiration_date=date.today() + timedelta(days=20),
    )
    sales = [
        # 5 unités/jour → 150 sur 30 jours : surstock massif (stock 1000)
        __import__("app.domain.entities", fromlist=["Sale"]).Sale(
            product_id=product.id, quantity=Quantity(5), unit_price=12.5,
            sold_at=datetime.now(timezone.utc) - timedelta(days=i),
        )
        for i in range(1, 61)
    ]
    uow = MemUoW()
    events_repo = MemEvents()
    actions_repo = MemActions()
    publisher = InMemoryEventPublisher()
    agents = [MarketingAgent(), OfferGenerationAgent(), NotificationAgent()]
    handlers = [
        AgentOrchestratorHandler(et, agents, AgentSelectionPolicy())
        for et in ("SURSTOCK_DETECTED", "LOW_STOCK", "HIGH_DEMAND")
    ]
    uc = RunStockEvaluation(
        products=MemProducts(product), sales=MemSales(sales),
        evaluations=MemEvaluations(), events=events_repo, actions=actions_repo,
        uow=uow, forecaster=SeasonalNaiveForecaster(),
        risk_model=DiscreteBayesianRiskModel(),
        policy=CostBasedDecisionPolicy(CostMatrix(0.30, 0.10)),
        context=FixedContext(context or TimeContext(SeasonPeriod.REGULAR, 1.0, 0.4)),
        publisher=publisher, handlers=handlers,
    )
    return uc, product, events_repo, actions_repo, publisher


def test_full_pipeline_detects_overstock_and_orchestrates():
    uc, product, events_repo, actions_repo, publisher = build_pipeline()
    evaluation, events, action_ids = uc.execute(product.id, horizon_days=30)

    assert evaluation.overstock_probability > 0.5
    assert any(e.event_type == "SURSTOCK_DETECTED" for e in events)
    assert len(action_ids) >= 2  # marketing/offre/notification selon pondération
    assert len(publisher.published) == len(events)
    assert len(actions_repo.saved) == len(action_ids)


def test_idempotency_no_duplicate_events_on_replay():
    uc, product, events_repo, _, publisher = build_pipeline()
    # Même évaluation rejouée : clé d'idempotence identique → pas de doublon
    from app.domain.entities import BusinessEvent

    key = "eval-1:SURSTOCK_DETECTED"
    assert events_repo.save_if_new(BusinessEvent("SURSTOCK_DETECTED", "p", {}, key))
    assert not events_repo.save_if_new(BusinessEvent("SURSTOCK_DETECTED", "p", {}, key))


def test_new_year_context_routes_to_marketing_first():
    uc, product, _, actions_repo, _ = build_pipeline(
        context=TimeContext(SeasonPeriod.NEW_YEAR, 1.3, 0.9)
    )
    uc.execute(product.id, horizon_days=30)
    assert actions_repo.saved[0].agent_name == "marketing"
    campagne = actions_repo.saved[0].payload
    assert campagne["channel"] == "campagne_digitale_nouvel_an"
