"""Tests du contexte temporel : la période pilote le comportement (Nouvel An → marketing)."""

from datetime import date

from app.domain.value_objects import SeasonPeriod
from app.infrastructure.context.calendar_context import CalendarContextProvider


def test_new_year_prioritizes_marketing():
    ctx = CalendarContextProvider().current(date(2026, 1, 5))
    assert ctx.period is SeasonPeriod.NEW_YEAR
    assert ctx.marketing_priority >= 0.85
    assert ctx.demand_multiplier > 1.0


def test_ramadan_window():
    ctx = CalendarContextProvider().current(date(2026, 3, 15))
    assert ctx.period is SeasonPeriod.RAMADAN


def test_black_friday_window():
    ctx = CalendarContextProvider().current(date(2026, 11, 27))
    assert ctx.period is SeasonPeriod.BLACK_FRIDAY


def test_regular_outside_windows():
    ctx = CalendarContextProvider().current(date(2026, 5, 10))
    assert ctx.period is SeasonPeriod.REGULAR
    assert ctx.demand_multiplier == 1.0


def test_custom_rules_are_pluggable():
    from app.infrastructure.context.calendar_context import PeriodRule

    rules = (PeriodRule(SeasonPeriod.NEW_YEAR, (6, 1), (6, 30), 2.0, 1.0),)
    ctx = CalendarContextProvider(rules).current(date(2026, 6, 15))
    assert ctx.period is SeasonPeriod.NEW_YEAR  # règle custom, zéro code modifié
