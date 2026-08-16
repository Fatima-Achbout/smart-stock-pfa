"""Objets-valeur immutables du domaine.

Pourquoi des value objects plutôt que des types primitifs : les invariants
(quantité >= 0, probabilité dans [0,1]) sont garantis à la construction,
il est impossible de représenter un état invalide.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum


class RiskLevel(str, Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


@dataclass(frozen=True)
class Quantity:
    value: int

    def __post_init__(self) -> None:
        if self.value < 0:
            raise ValueError("Une quantité ne peut pas être négative")


@dataclass(frozen=True)
class Probability:
    value: float

    def __post_init__(self) -> None:
        if not 0.0 <= self.value <= 1.0:
            raise ValueError(f"Probabilité hors de [0,1] : {self.value}")


@dataclass(frozen=True)
class RiskDistribution:
    """Distribution de probabilité sur les niveaux de risque (somme == 1)."""

    low: float
    medium: float
    high: float

    def __post_init__(self) -> None:
        for name, v in (("low", self.low), ("medium", self.medium), ("high", self.high)):
            if not 0.0 <= v <= 1.0:
                raise ValueError(f"Composante {name} hors de [0,1] : {v}")
        total = self.low + self.medium + self.high
        if not 0.999 <= total <= 1.001:
            raise ValueError(f"La distribution doit sommer à 1, obtenu {total:.6f}")

    def probability_of(self, level: RiskLevel) -> float:
        return {"low": self.low, "medium": self.medium, "high": self.high}[level.value]

    def expected_level(self) -> RiskLevel:
        return max(
            (RiskLevel.LOW, self.low),
            (RiskLevel.MEDIUM, self.medium),
            (RiskLevel.HIGH, self.high),
            key=lambda t: t[1],
        )[0]


class SeasonPeriod(str, Enum):
    """Périodes commerciales reconnues par le contexte temporel."""

    NEW_YEAR = "new_year"
    RAMADAN = "ramadan"
    SUMMER = "summer"
    BACK_TO_SCHOOL = "back_to_school"
    BLACK_FRIDAY = "black_friday"
    END_OF_YEAR = "end_of_year"
    REGULAR = "regular"


@dataclass(frozen=True)
class TimeContext:
    """Contexte temporel discrétisé injecté dans le réseau bayésien et les politiques."""

    period: SeasonPeriod
    demand_multiplier: float  # effet attendu de la période sur la demande
    marketing_priority: float  # poids [0,1] donné aux actions marketing

    def __post_init__(self) -> None:
        if self.demand_multiplier <= 0:
            raise ValueError("demand_multiplier doit être > 0")
        if not 0.0 <= self.marketing_priority <= 1.0:
            raise ValueError("marketing_priority doit être dans [0,1]")
