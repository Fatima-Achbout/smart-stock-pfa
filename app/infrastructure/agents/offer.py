"""Agent Génération d'Offres : remise calibrée sur la probabilité de surstock,
plafonnée par le garde-fou de sécurité (jamais plus de 50 %).
"""

from __future__ import annotations

from app.domain.entities import OrchestratorAction
from app.domain.events import DomainEvent
from app.domain.value_objects import TimeContext
from app.infrastructure.agents.base import BaseAgent


class OfferGenerationAgent(BaseAgent):
    name = "offer_generation"
    handles = frozenset({"SURSTOCK_DETECTED"})

    def act(self, event: DomainEvent, context: TimeContext) -> OrchestratorAction:
        p = float(event.payload.get("overstock_probability", 0.5))
        # Remise proportionnelle au risque : 10 % à p=0.5 jusqu'à 40 % à p=1
        raw = 0.10 + 0.60 * max(0.0, p - 0.5)
        discount = round(self._bounded_discount(raw), 3)
        # En haute saison, on préfère la visibilité (marketing) à la remise
        if context.marketing_priority >= 0.7:
            discount = round(max(0.05, discount * 0.7), 3)
        return self._action(
            event,
            action_type="create_offer",
            payload={
                "product_id": event.product_id,
                "discount_rate": discount,
                "duration_days": 14 if context.marketing_priority >= 0.7 else 7,
                "justification": f"p(surstock)={p:.2f}, période={context.period.value}",
            },
        )
