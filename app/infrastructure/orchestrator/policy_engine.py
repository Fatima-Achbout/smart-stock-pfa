"""Moteur d'orchestration : sélection des agents par table de politique.

Pourquoi une PolicyRegistry et non des if/elif : la règle « en Nouvel An le
marketing passe d'abord » est une DONNÉE (poids par période), pas du code.
Ajouter un agent ou une période ne modifie aucune ligne existante (OCP).
"""

from __future__ import annotations

from dataclasses import dataclass, field

from app.domain.events import DomainEvent
from app.domain.ports import Agent, EventHandler
from app.domain.value_objects import SeasonPeriod, TimeContext


@dataclass(frozen=True)
class AgentSelection:
    agent: Agent
    weight: float


@dataclass
class AgentSelectionPolicy:
    """Poids par (type d'événement, période). Défaut = poids de base de l'agent."""

    base_weights: dict[str, float] = field(default_factory=lambda: {
        "marketing": 1.0,
        "offer_generation": 1.0,
        "commercial": 0.9,
        "notification": 1.0,
    })
    # Multiplicateurs par période : Nouvel An → marketing boosté, remises réduites
    period_modifiers: dict[SeasonPeriod, dict[str, float]] = field(default_factory=lambda: {
        SeasonPeriod.NEW_YEAR: {"marketing": 1.8, "offer_generation": 0.7, "commercial": 0.8},
        SeasonPeriod.RAMADAN: {"marketing": 1.5, "offer_generation": 0.9, "commercial": 1.0},
        SeasonPeriod.BLACK_FRIDAY: {"marketing": 1.4, "offer_generation": 1.3, "commercial": 0.9},
        SeasonPeriod.END_OF_YEAR: {"marketing": 1.6, "offer_generation": 0.9, "commercial": 0.9},
        SeasonPeriod.BACK_TO_SCHOOL: {"marketing": 1.2, "offer_generation": 1.0, "commercial": 1.0},
        SeasonPeriod.SUMMER: {"marketing": 1.1, "offer_generation": 1.0, "commercial": 1.0},
        SeasonPeriod.REGULAR: {"marketing": 1.0, "offer_generation": 1.0, "commercial": 1.0},
    })

    def rank(self, agents: list[Agent], event_type: str, context: TimeContext) -> list[AgentSelection]:
        mods = self.period_modifiers.get(context.period, {})
        selections = []
        for agent in agents:
            if not agent.can_handle(event_type):
                continue
            base = self.base_weights.get(agent.name, 1.0)
            weight = base * mods.get(agent.name, 1.0)
            # La priorité marketing du contexte amplifie le poids marketing
            if agent.name == "marketing":
                weight *= 0.5 + context.marketing_priority
            selections.append(AgentSelection(agent=agent, weight=weight))
        selections.sort(key=lambda s: s.weight, reverse=True)
        return selections


class AgentOrchestratorHandler:
    """EventHandler générique : délègue aux agents selon la politique de sélection.

    Un seul handler pour tous les types d'événements — la sélection est
    entièrement déclarative (PolicyRegistry). Conforme au port EventHandler.
    """

    def __init__(
        self,
        event_type: str,
        agents: list[Agent],
        policy: AgentSelectionPolicy | None = None,
        max_actions: int = 3,
    ) -> None:
        self.event_type = event_type
        self._agents = agents
        self._policy = policy or AgentSelectionPolicy()
        self._max_actions = max_actions

    def handle(self, event: DomainEvent, context: TimeContext) -> list:
        ranked = self._policy.rank(self._agents, event.event_type, context)
        return [s.agent.act(event, context) for s in ranked[: self._max_actions]]
