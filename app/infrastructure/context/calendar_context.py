"""Fournisseur de contexte temporel : période commerciale, multiplicateur de
demande, priorité marketing.

Pourquoi un port dédié : le comportement « en période de Nouvel An, privilégier
le marketing » est une règle métier changeante — elle vit dans la configuration,
pas dans le code de l'orchestrateur. Ajouter une période = ajouter une entrée
dans PERIOD_RULES, sans toucher au reste.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from app.domain.value_objects import SeasonPeriod, TimeContext


@dataclass(frozen=True)
class PeriodRule:
    period: SeasonPeriod
    start: tuple[int, int]  # (mois, jour) inclus
    end: tuple[int, int]    # (mois, jour) inclus
    demand_multiplier: float
    marketing_priority: float


# Calendrier commercial par défaut (modifiable via configuration).
PERIOD_RULES: tuple[PeriodRule, ...] = (
    PeriodRule(SeasonPeriod.NEW_YEAR, (1, 1), (1, 15), 1.30, 0.90),
    PeriodRule(SeasonPeriod.RAMADAN, (3, 1), (4, 10), 1.45, 0.75),
    PeriodRule(SeasonPeriod.SUMMER, (6, 15), (8, 31), 1.20, 0.55),
    PeriodRule(SeasonPeriod.BACK_TO_SCHOOL, (8, 20), (9, 20), 1.25, 0.65),
    PeriodRule(SeasonPeriod.BLACK_FRIDAY, (11, 20), (12, 2), 1.60, 0.80),
    PeriodRule(SeasonPeriod.END_OF_YEAR, (12, 15), (12, 31), 1.40, 0.85),
)

REGULAR = TimeContext(period=SeasonPeriod.REGULAR, demand_multiplier=1.0, marketing_priority=0.40)


def _as_day_of_year(month_day: tuple[int, int], year: int) -> int:
    return date(year, month_day[0], month_day[1]).timetuple().tm_yday


class CalendarContextProvider:
    """Résout la période courante à partir de la date. Conforme au port ContextProvider."""

    def __init__(self, rules: tuple[PeriodRule, ...] = PERIOD_RULES) -> None:
        self._rules = rules

    def current(self, today: date | None = None) -> TimeContext:
        today = today or date.today()
        doy = today.timetuple().tm_yday
        for rule in self._rules:
            start = _as_day_of_year(rule.start, today.year)
            end = _as_day_of_year(rule.end, today.year)
            in_range = start <= doy <= end if start <= end else (doy >= start or doy <= end)
            if in_range:
                return TimeContext(
                    period=rule.period,
                    demand_multiplier=rule.demand_multiplier,
                    marketing_priority=rule.marketing_priority,
                )
        return REGULAR
