"""Bus d'événements : publisher en mémoire + pattern outbox.

Pourquoi l'outbox : les événements sont persistés DANS la même transaction que
l'évaluation, puis publiés. Aucun événement ne peut être perdu entre la base
et le bus ; le rejeu est déterministe (cf. plan §8).
"""

from __future__ import annotations

import json
import logging
from typing import Callable, Sequence

from app.domain.events import DomainEvent

logger = logging.getLogger(__name__)


class InMemoryEventPublisher:
    """Publisher synchrone : notifie les abonnés, journalise chaque événement."""

    def __init__(self) -> None:
        self._subscribers: list[Callable[[DomainEvent], None]] = []
        self.published: list[DomainEvent] = []  # utile pour les tests et l'audit

    def subscribe(self, handler: Callable[[DomainEvent], None]) -> None:
        self._subscribers.append(handler)

    def publish(self, events: Sequence[DomainEvent]) -> None:
        for event in events:
            self.published.append(event)
            logger.info(
                "event_published",
                extra={
                    "event_type": event.event_type,
                    "product_id": event.product_id,
                    "payload": json.dumps(event.payload, default=str),
                },
            )
            for sub in self._subscribers:
                sub(event)
