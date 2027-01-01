"""Value-level datetime / currency helpers (CIP-0003 Wave A).

Historical YAML names are kept, but arguments are resolved scalar/series
values — not whole DataFrames — for boundary-typed admission.
"""

from __future__ import annotations

from collections.abc import Callable
from datetime import date, datetime
from typing import Any


def _missing(value: Any) -> bool:
    if value is None:
        return True
    try:
        # pandas NA / NaN
        if value != value:  # noqa: PLR0124
            return True
    except Exception:
        pass
    return False


def _as_date(value: Any) -> date | None:
    if _missing(value):
        return None
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    if hasattr(value, "to_pydatetime"):
        try:
            dt = value.to_pydatetime()
        except (ValueError, TypeError):
            return None
        if isinstance(dt, datetime):
            return dt.date()
        if isinstance(dt, date):
            return dt
    return None


def _map_values(values: Any, fn: Callable[[Any], object]) -> Any:
    if isinstance(values, (list, tuple)):
        return [fn(v) for v in values]
    return fn(values)


def addmonth(value: Any) -> Any:
    """Month name from a date value (or list of dates)."""

    def one(v: Any) -> str | None:
        d = _as_date(v)
        return None if d is None else d.strftime("%B")

    return _map_values(value, one)


def addyear(value: Any) -> Any:
    """Year from a date value (or list of dates)."""

    def one(v: Any) -> int | None:
        d = _as_date(v)
        return None if d is None else d.year

    return _map_values(value, one)


def augmentmonth(value: Any, existing: Any = None) -> Any:
    """Use ``existing`` when present; otherwise month name from ``value``."""

    def one(v: Any, cur: Any) -> Any:
        return cur if not _missing(cur) else addmonth(v)

    if isinstance(value, (list, tuple)):
        if isinstance(existing, (list, tuple)):
            return [one(v, e) for v, e in zip(value, existing)]
        return [one(v, existing) for v in value]
    return one(value, existing)


def augmentyear(value: Any, existing: Any = None) -> Any:
    """Use ``existing`` when present; otherwise year from ``value``."""

    def one(v: Any, cur: Any) -> Any:
        return cur if not _missing(cur) else addyear(v)

    if isinstance(value, (list, tuple)):
        if isinstance(existing, (list, tuple)):
            return [one(v, e) for v, e in zip(value, existing)]
        return [one(v, existing) for v in value]
    return one(value, existing)


def augmentcurrency(amount: Any, sf: int = 0) -> Any:
    """Format a number (or sequence) with thousands separators."""
    fstr = f"{{0:,.{int(sf)}f}}"
    return _map_values(amount, lambda v: fstr.format(v))
