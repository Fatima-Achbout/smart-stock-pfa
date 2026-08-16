"""Agent Marketing : campagnes adaptées à la période commerciale.

En période de forte priorité marketing (Nouvel An, fin d'année…), c'est cet
agent qui produit l'action principale — la pondération vient du TimeContext,
pas d'un branchement dans le code.
"""

from __future__ import annotations

from app.domain.entities import OrchestratorAction
from app.domain.events import DomainEvent
from app.domain.value_objects import SeasonPeriod, TimeContext
from app.infrastructure.agents.base import BaseAgent

_CHANNEL_BY_PERIOD = {
    SeasonPeriod.NEW_YEAR: "campagne_digitale_nouvel_an",
    SeasonPeriod.RAMADAN: "campagne_ramadan_ftour",
    SeasonPeriod.SUMMER: "campagne_estivale",
    SeasonPeriod.BACK_TO_SCHOOL: "campagne_rentree",
    SeasonPeriod.BLACK_FRIDAY: "offres_black_friday",
    SeasonPeriod.END_OF_YEAR: "campagne_fetes_fin_annee",
    SeasonPeriod.REGULAR: "campagne_continue",
}


class MarketingAgent(BaseAgent):
    name = "marketing"
    handles = frozenset({"SURSTOCK_DETECTED", "HIGH_DEMAND"})

    def act(self, event: DomainEvent, context: TimeContext) -> OrchestratorAction:
        channel = _CHANNEL_BY_PERIOD[context.period]
        intensity = "forte" if context.marketing_priority >= 0.7 else "standard"
        copy = self._sanitize_copy(
            self._llm.draft(f"Campagne {channel}, produit {event.product_id}")
            if self._llm
            else f"Campagne {channel} (intensité {intensity}) pour le produit {event.product_id}."
        )
        return self._action(
            event,
            action_type="launch_campaign",
            payload={
                "channel": channel,
                "intensity": intensity,
                "period": context.period.value,
                "copy": copy,
                "marketing_priority": context.marketing_priority,
            },
        )
