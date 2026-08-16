"""Agent Commercial : actions B2B (déstockage grossistes, bundles) sur surstock."""

from __future__ import annotations

from app.domain.entities import OrchestratorAction
from app.domain.events import DomainEvent
from app.domain.value_objects import TimeContext
from app.infrastructure.agents.base import BaseAgent


class CommercialAgent(BaseAgent):
    name = "commercial"
    handles = frozenset({"SURSTOCK_DETECTED", "LOW_STOCK"})

    def act(self, event: DomainEvent, context: TimeContext) -> OrchestratorAction:
        if event.event_type == "LOW_STOCK":
            return self._action(
                event,
                action_type="expedite_restock",
                payload={
                    "product_id": event.product_id,
                    "coverage_days": event.payload.get("coverage_days"),
                    "priority": "haute",
                },
            )
        p = float(event.payload.get("overstock_probability", 0.5))
        volume_ratio = min(0.6, 0.2 + 0.4 * p)  # fraction du stock proposée en B2B
        return self._action(
            event,
            action_type="b2b_clearance",
            payload={
                "product_id": event.product_id,
                "volume_ratio": round(volume_ratio, 3),
                "channel": "grossistes",
                "justification": f"p(surstock)={p:.2f}",
            },
        )
