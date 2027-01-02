"""Summaries of series of numbers (CIP-0013)."""

from __future__ import annotations

import datetime
import itertools
from collections.abc import Mapping, Sequence
from typing import Any

import numpy as np

_DAYS_PER_YEAR = 365.25


def _floats(values: Sequence[Any] | np.ndarray) -> np.ndarray:
    """A one-dimensional array, with None as NaN."""
    return np.array([np.nan if v is None else v for v in values], dtype=float)


def mean_last_n(
    values: Sequence[Any] | np.ndarray,
    order: Sequence[Any] | np.ndarray,
    n: int = 3,
) -> float:
    """Mean of the ``n`` values that come last in ``order``, such as a year.

    The order of the input does not matter. Missing values (None or NaN) are
    skipped, so an earlier value takes the place of a later one that is missing.
    With fewer than ``n`` values, the mean is of those there are. With none, it
    is NaN.

    Raises an error if values tie for the last place, because the answer would
    depend on which was chosen.
    """
    if n < 1:
        raise ValueError(f"n must be at least 1, got {n}")
    found, when = _floats(values), _floats(order)
    if found.shape != when.shape:
        raise ValueError(
            f"values and order differ in length: {found.size} and {when.size}"
        )
    present = ~np.isnan(found)
    found, when = found[present], when[present]
    if np.isnan(when).any():
        raise ValueError("a value that is present has no place in order")
    if found.size == 0:
        return float("nan")
    ranked = np.argsort(when, kind="stable")
    if found.size > n and when[ranked[-n]] == when[ranked[-n - 1]]:
        raise ValueError(
            f"more than one value is at {when[ranked[-n]]:g} in order, "
            f"so the last {n} could be chosen in different ways"
        )
    return float(found[ranked[-n:]].mean())


def _ranks(values: np.ndarray) -> np.ndarray:
    """Ranks from 1, where equal values share the average of theirs."""
    _, at, count = np.unique(values, return_inverse=True, return_counts=True)
    last = count.cumsum()
    return (last - (count - 1) / 2)[at.reshape(-1)]


def _pearson(a: np.ndarray, b: np.ndarray) -> float:
    if a.size < 2 or np.ptp(a) == 0 or np.ptp(b) == 0:
        return float("nan")
    return float(np.clip(np.corrcoef(a, b)[0, 1], -1, 1))


def correlation_table(
    columns: Mapping[str, Sequence[Any] | np.ndarray],
) -> list[dict[str, Any]]:
    """One row for each pair, in the order of ``columns``, which maps names to lists.

    Each pair uses the places where both have a finite number, and ``n`` is how many
    there are. NaN with fewer than two, or if a column does not vary.
    """
    data = {str(name): _floats(values) for name, values in columns.items()}
    if len({a.size for a in data.values()}) > 1:
        raise ValueError(
            "lengths differ: " + ", ".join(f"{k} {a.size}" for k, a in data.items())
        )
    table = []
    for (first, a), (second, b) in itertools.combinations(data.items(), 2):
        both = np.isfinite(a) & np.isfinite(b)
        x, y = a[both], b[both]
        table.append(
            {
                "first": first,
                "second": second,
                "pearson": _pearson(x, y),
                "spearman": _pearson(_ranks(x), _ranks(y)),
                "n": int(both.sum()),
            }
        )
    return table


def _dated(
    dates: Sequence[Any] | np.ndarray, values: Sequence[Any] | np.ndarray
) -> tuple[np.ndarray, np.ndarray]:
    """Day numbers and values. Dates are ISO text, such as 2024-05-10."""
    days = np.array(
        [datetime.date.fromisoformat(str(d)).toordinal() for d in dates], dtype=float
    )
    found = _floats(values)
    if days.size != found.size:
        raise ValueError(f"lengths differ: {days.size} dates and {found.size} values")
    return days, found


def price_frontier(
    dates: Sequence[Any] | np.ndarray, prices: Sequence[Any] | np.ndarray
) -> dict[str, list[Any]]:
    """The cheapest price so far at each date, and where it falls.

    ``frontier`` has one price for each entry, in the order given. It counts every price
    up to and including that date, and is NaN before the first. Missing prices are
    skipped.

    ``falls`` lists the positions, in date order, of the entries that set a new low. The
    first price is one. Each date has at most one, its cheapest, and the first of equals.
    """
    days, price = _dated(dates, prices)
    if np.isinf(price).any() or (price < 0).any():
        raise ValueError("a price is negative or infinite")
    frontier = np.full(price.size, np.nan)
    falls: list[int] = []
    lowest = np.inf
    for day in np.unique(days):
        today = np.flatnonzero(days == day)
        known = today[~np.isnan(price[today])]
        if known.size:
            cheapest = known[np.argmin(price[known])]
            if price[cheapest] < lowest:
                lowest = price[cheapest]
                falls.append(int(cheapest))
        if falls:
            frontier[today] = lowest
    return {"frontier": frontier.tolist(), "falls": falls}


def log_linear_trend(
    dates: Sequence[Any] | np.ndarray, values: Sequence[Any] | np.ndarray
) -> dict[str, Any]:
    """Least squares on log10 of the values, against time in years of 365.25 days.

    ``fold_change`` is what a value is multiplied by in a year: 0.1 means ten times
    smaller. ``start_value`` is the fitted value on the earliest date used, ``start``.

    Missing values are skipped. The rates are NaN if fewer than two dates are left, and
    ``r_squared`` is also NaN if the values do not vary.
    """
    days, value = _dated(dates, values)
    used = ~np.isnan(value)
    days, value = days[used], value[used]
    if np.isinf(value).any() or (value <= 0).any():
        raise ValueError("every value must be positive and finite")
    found: dict[str, Any] = dict.fromkeys(
        ("slope", "fold_change", "r_squared", "start_value"), float("nan")
    )
    found["start"] = None
    if days.size:
        found["start"] = datetime.date.fromordinal(int(days.min())).isoformat()
    found["n"] = int(days.size)
    if np.unique(days).size > 1:
        years, logs = (days - days.min()) / _DAYS_PER_YEAR, np.log10(value)
        t, y = years - years.mean(), logs - logs.mean()
        slope = (t @ y) / (t @ t)
        found["slope"] = float(slope)
        with np.errstate(over="ignore"):
            found["fold_change"] = float(10**slope)
        found["start_value"] = float(10 ** (logs.mean() - slope * years.mean()))
        if np.ptp(logs):
            found["r_squared"] = float((t @ y) ** 2 / ((t @ t) * (y @ y)))
    return found
