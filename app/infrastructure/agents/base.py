"""Base commune des agents : garde-fous de sécurité sur les sorties.

Pourquoi des agents déterministes avec port LLM optionnel : chaque action
commerciale doit être reproductible et auditable. Le LLM (quand branché)
rédige, il ne décide jamais — les montants, remises et cibles viennent des
règles métier validées.
"""

from __future__ import annotations

import re
from typing import Protocol

from app.domain.entities import ActionStatus, OrchestratorAction
from app.domain.events import DomainEvent
from app.domain.value_objects import TimeContext

_MAX_DISCOUNT = 0.50  # garde-fou : jamais plus de 50 % de remise
# Claims interdits : « garanti(e) », « 100% », « illimité(e) ».
# NB : pas de \b final — « % » n'est pas un caractère de mot, la frontière
# ne matcherait jamais après « 100% » (bug détecté par test_agent_guardrails).
_BANNED_PATTERNS = re.compile(r"(?i)garanti\w*|100\s*%|illimit[ée]\w*")


class LLMProvider(Protocol):
    """Port optionnel de rédaction. Le LLM ne produit que du texte, jamais de décision."""

    def draft(self, prompt: str) -> str: ...


class BaseAgent:
    name: str = "base"
    handles: frozenset[str] = frozenset()

    def __init__(self, llm: LLMProvider | None = None) -> None:
        self._llm = llm

    def can_handle(self, event_type: str) -> bool:
        return event_type in self.handles

    def act(self, event: DomainEvent, context: TimeContext) -> OrchestratorAction:
        raise NotImplementedError

    # ------------------------------------------------------------ helpers
    def _bounded_discount(self, requested: float) -> float:
        """Borne toute remise proposée entre 5 % et le plafond de sécurité."""
        return max(0.05, min(requested, _MAX_DISCOUNT))

    def _sanitize_copy(self, text: str) -> str:
        """Filtre les promesses marketing interdites dans les textes générés."""
        return _BANNED_PATTERNS.sub("[claim retiré]", text).strip()

    def _action(self, event: DomainEvent, action_type: str, payload: dict) -> OrchestratorAction:
        return OrchestratorAction(
            event_id=event.event_id,
            agent_name=self.name,
            action_type=action_type,
            payload=payload,
            status=ActionStatus.PENDING,
        )
