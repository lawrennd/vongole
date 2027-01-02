"""Summaries of series of numbers (CIP-0013)."""

from __future__ import annotations

import itertools
from collections.abc import Mapping, Sequence
from typing import Any

import numpy as np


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
