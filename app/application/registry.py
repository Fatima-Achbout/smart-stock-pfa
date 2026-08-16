"""Registre générique + découverte de plugins par entry points.

Pourquoi : c'est LE mécanisme Open/Closed du projet. Ajouter un forecaster,
un modèle de risque, un agent ou une politique = créer une classe et la
déclarer dans `pyproject.toml`. Aucun `if/elif` sur le type nulle part.
"""

from __future__ import annotations

from importlib.metadata import entry_points
from typing import Callable, Generic, TypeVar

T = TypeVar("T")


class Registry(Generic[T]):
    """Registre nom → fabrique. Enregistrement explicite ou via entry points."""

    def __init__(self, entry_point_group: str | None = None) -> None:
        self._factories: dict[str, Callable[[], T]] = {}
        self._group = entry_point_group
        self._loaded = False

    def register(self, name: str, factory: Callable[[], T]) -> None:
        if not name:
            raise ValueError("Le nom d'enregistrement est obligatoire")
        self._factories[name] = factory

    def _load_entry_points(self) -> None:
        if self._loaded or self._group is None:
            return
        self._loaded = True
        for ep in entry_points(group=self._group):
            if ep.name not in self._factories:
                cls = ep.load()
                self._factories[ep.name] = cls

    def names(self) -> list[str]:
        self._load_entry_points()
        return sorted(self._factories)

    def get(self, name: str) -> T:
        self._load_entry_points()
        try:
            return self._factories[name]()
        except KeyError:
            raise KeyError(
                f"'{name}' inconnu dans le registre ({self._group}). "
                f"Disponibles : {sorted(self._factories)}"
            ) from None


# Groupes d'entry points déclarés dans pyproject.toml
FORECASTERS = "smart_stock.forecasters"
RISK_MODELS = "smart_stock.risk_models"
AGENTS = "smart_stock.agents"
POLICIES = "smart_stock.policies"
