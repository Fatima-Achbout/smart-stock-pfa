"""Agent Notification : alerte les responsables sur tout événement métier.

Destinataires et canaux externalisés (configuration), jamais de donnée
sensible dans le payload.
"""

from __future__ import annotations

from app.domain.entities import OrchestratorAction
from app.domain.events import DomainEvent
from app.domain.value_objects import TimeContext
from app.infrastructure.agents.base import BaseAgent

_SEVERITY = {"SURSTOCK_DETECTED": "warning", "LOW_STOCK": "critical", "HIGH_DEMAND": "info"}


class NotificationAgent(BaseAgent):
    name = "notification"
    handles = frozenset({"SURSTOCK_DETECTED", "LOW_STOCK", "HIGH_DEMAND"})

    def act(self, event: DomainEvent, context: TimeContext) -> OrchestratorAction:
        return self._action(
            event,
            action_type="notify",
            payload={
                "severity": _SEVERITY.get(event.event_type, "info"),
                "subject": f"[{event.event_type}] produit {event.product_id}",
                "period": context.period.value,
            },
        )
