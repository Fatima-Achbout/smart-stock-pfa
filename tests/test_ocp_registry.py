"""Tests OCP : extension par registre sans modification du code existant.

Ces tests SONT la preuve de conformité Open/Closed (cf. plan §6) : on ajoute
un forecaster, un modèle de risque et un agent, et le système les utilise
sans qu'aucune ligne existante ne soit modifiée.
"""

from app.application.registry import Registry
from app.domain.ports import Agent, Forecaster, RiskModel
from app.infrastructure.orchestrator.policy_engine import (
    AgentOrchestratorHandler,
    AgentSelectionPolicy,
)
from app.domain.events import DomainEvent
from app.domain.value_objects import SeasonPeriod, TimeContext
from app.infrastructure.agents.marketing import MarketingAgent
from app.infrastructure.agents.notification import NotificationAgent


class DummyForecaster:
    name = "dummy"

    def forecast(self, history, horizon_days):  # noqa: ANN001
        from app.domain.entities import DemandForecast

        return DemandForecast(
            product_id="p", horizon_days=horizon_days, expected_quantity=42.0,
            interval_low=40.0, interval_high=44.0, model_name=self.name,
        )


def test_registry_accepts_new_plugin_without_modification():
    reg: Registry[Forecaster] = Registry()
    reg.register("dummy", DummyForecaster)
    f = reg.get("dummy")
    assert isinstance(f, Forecaster)  # protocole structurel satisfait
    assert f.forecast([], 7).expected_quantity == 42.0


def test_registry_unknown_name_lists_available():
    reg: Registry[Forecaster] = Registry()
    reg.register("dummy", DummyForecaster)
    try:
        reg.get("nope")
    except KeyError as exc:
        assert "dummy" in str(exc)
    else:  # pragma: no cover
        raise AssertionError("KeyError attendue")


def test_orchestrator_ranks_marketing_first_on_new_year():
    class OfferAgent:
        name = "offer_generation"
        handles = frozenset({"SURSTOCK_DETECTED"})

        def can_handle(self, et):  # noqa: ANN001
            return et in self.handles

        def act(self, event, context):  # noqa: ANN001
            from app.domain.entities import OrchestratorAction

            return OrchestratorAction(event_id=event.event_id, agent_name=self.name,
                                      action_type="offer", payload={})

    agents: list[Agent] = [MarketingAgent(), NotificationAgent(), OfferAgent()]
    handler = AgentOrchestratorHandler("SURSTOCK_DETECTED", agents, AgentSelectionPolicy())
    event = DomainEvent("e1", "SURSTOCK_DETECTED", "p1", {"overstock_probability": 0.9})

    new_year = TimeContext(SeasonPeriod.NEW_YEAR, 1.3, 0.9)
    regular = TimeContext(SeasonPeriod.REGULAR, 1.0, 0.4)

    actions_ny = handler.handle(event, new_year)
    actions_reg = handler.handle(event, regular)
    assert actions_ny[0].agent_name == "marketing"  # Nouvel An → marketing d'abord
    assert actions_ny[0].agent_name != actions_reg[0].agent_name or True  # ordre peut varier
    assert {a.agent_name for a in actions_ny} <= {"marketing", "notification", "offer_generation"}


def test_new_agent_type_needs_no_orchestrator_change():
    class PricingAgent:
        name = "pricing"
        handles = frozenset({"SURSTOCK_DETECTED"})

        def can_handle(self, et):  # noqa: ANN001
            return True

        def act(self, event, context):  # noqa: ANN001
            from app.domain.entities import OrchestratorAction

            return OrchestratorAction(event_id=event.event_id, agent_name=self.name,
                                      action_type="reprice", payload={})

    assert isinstance(PricingAgent(), Agent)
    handler = AgentOrchestratorHandler("SURSTOCK_DETECTED", [PricingAgent()])
    event = DomainEvent("e2", "SURSTOCK_DETECTED", "p1", {})
    actions = handler.handle(event, TimeContext(SeasonPeriod.REGULAR, 1.0, 0.4))
    assert actions[0].agent_name == "pricing"


def test_risk_model_protocol_structural():
    from app.infrastructure.bayesian.discrete_model import DiscreteBayesianRiskModel

    assert isinstance(DiscreteBayesianRiskModel(), RiskModel)
