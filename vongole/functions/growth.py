"""Growth accounting, for productivity by industry (CIP-0013).

Growth rates are fractions for each year, so 0.01 is 1% a year. A missing value is
None or NaN, and gives NaN.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

import numpy as np

MAX_INDUSTRIES = 22

# A list of numbers, where None is missing
_Numbers = Sequence[Any] | np.ndarray


def _floats(values: Any) -> np.ndarray:
    """An array, with None as NaN. A single number stays a single number."""
    if values is None or np.ndim(values) == 0:
        return np.array(np.nan if values is None else values, dtype=float)
    return np.array([np.nan if v is None else v for v in values], dtype=float)


def _same_length(**arrays: np.ndarray) -> None:
    if len({a.shape for a in arrays.values()}) > 1:
        raise ValueError(
            "lengths differ: " + ", ".join(f"{k} {a.size}" for k, a in arrays.items())
        )


def _usable(levels: np.ndarray) -> np.ndarray:
    """Present, positive and finite."""
    return (levels > 0) & np.isfinite(levels)


def _check_years(years: float) -> None:
    if not years > 0:
        raise ValueError(f"years must be positive, got {years}")


def _growth(start: np.ndarray, end: np.ndarray, years: float) -> np.ndarray:
    valid = _usable(start) & _usable(end)
    ratio = np.divide(end, start, out=np.full(valid.shape, np.nan), where=valid)
    return ratio ** (1 / years) - 1


def growth_rate(start: Any, end: Any, years: float) -> Any:
    """Growth of a number, or of each member of a list.

    NaN where a level is missing, infinite or not positive.
    """
    _check_years(years)
    first, last = _floats(start), _floats(end)
    _same_length(start=first, end=last)
    return _growth(first, last, years).tolist()


def weighted_mean(values: _Numbers, weights: _Numbers) -> float:
    """NaN if no pair is complete, or if the weights of those that are add up to zero."""
    found, weight = _floats(values), _floats(weights)
    _same_length(values=found, weights=weight)
    if (weight < 0).any():
        raise ValueError("a weight is negative")
    present = ~(np.isnan(found) | np.isnan(weight))
    total = weight[present].sum()
    return (
        float(found[present] @ weight[present] / total) if total > 0 else float("nan")
    )


def growth_contributions(
    share_start: _Numbers,
    share_end: _Numbers,
    productivity_start: _Numbers,
    productivity_end: _Numbers,
    total_start: float,
    total_end: float,
    years: float,
    method: str = "share_x_growth",
) -> list[float]:
    """One contribution for each industry, by one of two methods.

    ``share_x_growth`` is the industry's average share times its growth.

    ``endpoints`` is total growth times the part of the change in total
    productivity that comes from the industry, ``s1 * p1 - s0 * p0``. If the
    shares are of hours and every industry is included, the contributions add up
    to total growth. With other shares, such as of value added, they need not.
    """
    _check_years(years)
    s0, s1 = _floats(share_start), _floats(share_end)
    p0, p1 = _floats(productivity_start), _floats(productivity_end)
    _same_length(
        share_start=s0, share_end=s1, productivity_start=p0, productivity_end=p1
    )
    if method == "share_x_growth":
        return ((s0 + s1) / 2 * _growth(p0, p1, years)).tolist()
    if method == "endpoints":
        t0, t1 = _floats(total_start), _floats(total_end)
        change = float(t1 - t0)
        if not abs(change) > 0:
            return [float("nan")] * s0.size
        return ((s1 * p1 - s0 * p0) / change * _growth(t0, t1, years)).tolist()
    raise ValueError(f"method must be share_x_growth or endpoints, got {method!r}")


def residual_growth(
    total_output_start: float,
    total_output_end: float,
    total_hours_start: float,
    total_hours_end: float,
    excluded_output_start: _Numbers,
    excluded_output_end: _Numbers,
    excluded_hours_start: _Numbers,
    excluded_hours_end: _Numbers,
    years: float,
) -> float:
    """Take the excluded industries' output and hours from the total, and measure the rest.

    Chain-linked output does not add up exactly across industries, so with such
    data this is an approximation, and ``chained_residual_growth`` is better. NaN if an excluded industry has a missing
    value, or if nothing is left.
    """
    _check_years(years)
    excluded = {
        "excluded_output_start": _floats(excluded_output_start),
        "excluded_output_end": _floats(excluded_output_end),
        "excluded_hours_start": _floats(excluded_hours_start),
        "excluded_hours_end": _floats(excluded_hours_end),
    }
    _same_length(**excluded)
    totals = (total_output_start, total_output_end, total_hours_start, total_hours_end)
    left = [
        float(_floats(t) - e.sum())
        for t, e in zip(totals, excluded.values(), strict=True)
    ]
    if not all(value > 0 for value in left):
        return float("nan")
    output_start, output_end, hours_start, hours_end = left
    return float(
        _growth(
            np.array(output_start / hours_start),
            np.array(output_end / hours_end),
            years,
        )
    )


def _by_year(rows: Sequence[Any] | np.ndarray, years: int) -> np.ndarray:
    """One row for each industry and one column for each year. There may be no rows."""
    table = [_floats(row) for row in rows]
    if any(row.shape != (years,) for row in table):
        raise ValueError(
            f"lengths differ: expected {years} years, got {[row.size for row in table]}"
        )
    return np.array(table).reshape(len(table), years)


def chained_residual_growth(
    total_output: _Numbers,
    total_hours: _Numbers,
    total_value: _Numbers,
    excluded_output: _Numbers,
    excluded_hours: _Numbers,
    excluded_value: _Numbers,
) -> float:
    """The same question as ``residual_growth``, for chain-linked output.

    Totals have one number for each consecutive year. Each excluded industry has a
    list like them. ``value`` is value added in current prices.

    The total's growth in a year is the average of its parts' growth, weighted by
    their shares of value, so the growth of the rest follows from that of the
    excluded industries (a Tornqvist index). Only growth rates of output are used.
    The year that the volumes refer to therefore makes no difference.

    NaN if any value is missing or not positive, or if nothing is left.
    """
    output, hours, value = (
        _floats(total_output),
        _floats(total_hours),
        _floats(total_value),
    )
    _same_length(total_output=output, total_hours=hours, total_value=value)
    if output.size < 2:
        raise ValueError("at least two years are needed")
    out_output, out_hours, out_value = (
        _by_year(rows, output.size)
        for rows in (excluded_output, excluded_hours, excluded_value)
    )
    if not len(out_output) == len(out_hours) == len(out_value):
        raise ValueError(
            "lengths differ: each excluded industry needs output, hours and value"
        )

    rest_hours = hours - out_hours.sum(axis=0)
    share = out_value / value
    share = (share[:, 1:] + share[:, :-1]) / 2
    rest_share = 1 - share.sum(axis=0)
    levels = (
        output,
        hours,
        value,
        out_output,
        out_hours,
        out_value,
        rest_hours,
        rest_share,
    )
    if not all(_usable(level).all() for level in levels):
        return float("nan")
    rest_output = (
        np.diff(np.log(output)) - (share * np.diff(np.log(out_output))).sum(axis=0)
    ) / rest_share
    change = rest_output.sum() - np.log(rest_hours[-1] / rest_hours[0])
    return float(np.expm1(change / (output.size - 1)))


def _growth_of_every_group(
    output_start: np.ndarray,
    output_end: np.ndarray,
    hours_start: np.ndarray,
    hours_end: np.ndarray,
    years: float,
) -> np.ndarray:
    """Growth for each of the 2^n groups of industries. Bit i of the position is industry i."""

    def sums(values: np.ndarray) -> np.ndarray:
        total = np.zeros(1)
        for value in values:
            total = np.concatenate([total, total + value])
        return total[1:]

    ratio = sums(output_end) / sums(hours_end) * sums(hours_start) / sums(output_start)
    return np.concatenate([[0.0], ratio ** (1 / years) - 1])


def shapley_growth_gap(
    output_start: _Numbers,
    output_end: _Numbers,
    hours_start: _Numbers,
    hours_end: _Numbers,
    other_output_start: _Numbers,
    other_output_end: _Numbers,
    other_hours_start: _Numbers,
    other_hours_end: _Numbers,
    years: float,
) -> list[float]:
    """Share out the gap in productivity growth, this economy's less the other's.

    The value of a group of industries is the growth of its output for each hour,
    in this economy less the other. An industry's share is its average effect on
    that value as industries are added in every possible order. The shares add up
    to the gap for all the industries together.

    The shares depend on how the economy is divided into industries, so one
    industry's share changes if others are merged. Output is added up across
    industries, which is an approximation if it is chain-linked.

    The result is exact. The work doubles with each industry, so there is a limit
    of 22. Every level must be present and positive.
    """
    _check_years(years)
    here = [_floats(v) for v in (output_start, output_end, hours_start, hours_end)]
    there = [
        _floats(v)
        for v in (
            other_output_start,
            other_output_end,
            other_hours_start,
            other_hours_end,
        )
    ]
    levels = [*here, *there]
    n = here[0].size
    if len({a.shape for a in levels}) > 1:
        raise ValueError(f"lengths differ: {[a.size for a in levels]}")
    if n > MAX_INDUSTRIES:
        raise ValueError(f"at most {MAX_INDUSTRIES} industries, got {n}")
    if not all(_usable(a).all() for a in levels):
        raise ValueError("every level must be present and positive")
    if n == 0:
        return []

    gap = _growth_of_every_group(*here, years) - _growth_of_every_group(*there, years)
    # How many industries are in each group of the other n - 1
    size = np.zeros(1, dtype=int)
    for _ in range(n - 1):
        size = np.concatenate([size, size + 1])
    # A group of k comes before the industry in k! (n - k - 1)! of the n! orders
    weight = np.ones(n)
    for k in range(1, n):
        weight[k] = weight[k - 1] * k / (n - k)
    weight = (weight / n)[size]
    shares = []
    for i in range(n):
        groups = gap.reshape(-1, 2, 1 << i)
        shares.append(float(weight @ (groups[:, 1] - groups[:, 0]).ravel()))
    return shares
