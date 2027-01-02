"""Two-sided networks, such as countries and the products they export (CIP-0013).

A network joins rows, such as countries, to columns, such as products. It is given as
matching lists, ``rows`` and ``cols``, with one entry for each link. Labels can be any
text. Scores are returned with their labels, in sorted order.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

import numpy as np

# One entry for each link
_Column = Sequence[Any] | np.ndarray


def _indexed(labels: _Column) -> tuple[list[str], np.ndarray]:
    """The sorted labels, and the position of each entry among them."""
    names, at = np.unique(
        np.array([str(v) for v in labels], dtype=str), return_inverse=True
    )
    return names.tolist(), at.reshape(-1)


def _links(
    rows: _Column, cols: _Column
) -> tuple[list[str], np.ndarray, list[str], np.ndarray]:
    row_names, r = _indexed(rows)
    col_names, c = _indexed(cols)
    if r.size != c.size:
        raise ValueError(f"lengths differ: {r.size} rows and {c.size} cols")
    if np.unique(r * max(len(col_names), 1) + c).size < r.size:
        raise ValueError("a link appears more than once")
    return row_names, r, col_names, c


def revealed_comparative_advantage(
    rows: _Column, cols: _Column, values: _Column
) -> list[float]:
    """The share of a column in its row's total, over its share of the whole.

    This is the Balassa index. Above 1, a country exports more of a product than its
    size would suggest.
    A missing value gives NaN, and is left out of the totals.
    """
    row_names, r, col_names, c = _links(rows, cols)
    value = np.array([np.nan if v is None else v for v in values], dtype=float)
    if value.size != r.size:
        raise ValueError(f"lengths differ: {r.size} links and {value.size} values")
    if (value < 0).any() or np.isinf(value).any():
        raise ValueError("a value is negative or infinite")
    known = np.nan_to_num(value)
    by_row = np.bincount(r, known, len(row_names))
    by_col = np.bincount(c, known, len(col_names))
    with np.errstate(invalid="ignore", divide="ignore"):
        return (value / by_row[r] / (by_col[c] / known.sum())).tolist()


def filter_bipartite_support(
    rows: _Column, cols: _Column, min_row_links: int = 1, min_col_links: int = 1
) -> dict[str, Any]:
    """Drop rows and columns with too few links, and repeat until nothing changes.

    Dropping a column can leave a row with too few, so one pass is not enough. The
    result does not depend on the order of dropping. There may be nothing left.
    """
    row_names, r, col_names, c = _links(rows, cols)
    keep = np.ones(r.size, dtype=bool)
    rounds = 0
    while True:
        by_row = np.bincount(r[keep], minlength=len(row_names))
        by_col = np.bincount(c[keep], minlength=len(col_names))
        enough = (by_row[r] >= min_row_links) & (by_col[c] >= min_col_links)
        if not (keep & ~enough).any():
            break
        keep &= enough
        rounds += 1
    return {
        "rows": [row_names[i] for i in r[keep]],
        "cols": [col_names[i] for i in c[keep]],
        "rounds": rounds,
    }


def fitness_complexity(
    rows: _Column, cols: _Column, tolerance: float = 1e-10, max_iterations: int = 10000
) -> dict[str, Any]:
    """Fitness is the sum of a row's Complexities. Complexity is one over the sum of
    one over its rows' Fitness, so the least fit row matters most.

    Each has a mean of 1. Iteration stops when no score changes by more than
    ``tolerance``. Some scores can tend to zero: see ``sinkhorn_scaling``. No links
    are filtered out, so filter first if that is needed.
    """
    if max_iterations < 1:
        raise ValueError("max_iterations must be at least 1")
    row_names, r, col_names, c = _links(rows, cols)
    fitness, complexity = np.ones(len(row_names)), np.ones(len(col_names))
    iterations, converged = 0, not r.size
    while not converged and iterations < max_iterations:
        new_fitness = np.bincount(r, complexity[c], len(row_names))
        new_fitness /= new_fitness.mean()
        with np.errstate(divide="ignore", over="ignore"):
            new_complexity = 1 / np.bincount(c, 1 / new_fitness[r], len(col_names))
        new_complexity /= new_complexity.mean()
        change = max(
            np.abs(new_fitness - fitness).max(),
            np.abs(new_complexity - complexity).max(),
        )
        fitness, complexity = new_fitness, new_complexity
        iterations += 1
        converged = bool(change < tolerance)
    return {
        "row_labels": row_names,
        "fitness": fitness.tolist(),
        "col_labels": col_names,
        "complexity": complexity.tolist(),
        "iterations": iterations,
        "converged": converged,
    }


def _standard(values: np.ndarray) -> np.ndarray:
    return (values - values.mean()) / values.std()


def economic_complexity_index(
    rows: _Column, cols: _Column, n_eigenvalues: int = 4
) -> dict[str, Any]:
    """ECI is the second eigenvector of the projection matrix ``D_r^-1 M D_c^-1 M^T``.

    That matrix is not symmetric. The symmetric ``S S^T``, where
    ``S = D_r^-1/2 M D_c^-1/2``, has the same eigenvalues, and its eigenvectors
    divided by the square root of each row's links are those of the projection.

    A column's PCI is the mean ECI of its rows. Both have a mean of 0 and a standard
    deviation of 1, and ECI rises with the number of links. Where that
    does not settle the sign, the first row is positive.

    ``eigenvalues`` are the largest, in order, and the first is always 1. If the
    second and third are equal the ECI is not unique, and if they are close it is
    sensitive to small changes in the data.
    """
    row_names, r, col_names, c = _links(rows, cols)
    if len(row_names) < 3 or len(col_names) < 2:
        raise ValueError("at least 3 rows and 2 columns are needed")
    row_links, col_links = np.bincount(r).astype(float), np.bincount(c).astype(float)
    scaled = np.zeros((len(row_names), len(col_names)))
    scaled[r, c] = 1 / np.sqrt(row_links[r] * col_links[c])
    symmetric = scaled @ scaled.T
    eigenvalues = np.linalg.eigvalsh(symmetric)[::-1]
    # Without the first eigenvector, the largest that is left is the one wanted, even
    # if the network is in separate parts and 1 is repeated
    first = np.sqrt(row_links / row_links.sum())
    _, vectors = np.linalg.eigh(symmetric - np.outer(first, first))
    eci = vectors[:, -1] / np.sqrt(row_links)
    tilt = np.corrcoef(eci, row_links)[0, 1] if np.ptp(row_links) else 0.0
    if abs(tilt) < 1e-9:
        # Links do not settle the sign, and rounding must not, so the first row does
        tilt = eci[np.argmax(np.abs(eci) > 1e-9)]
    if tilt < 0:
        eci = -eci
    pci = np.bincount(c, eci[r]) / col_links
    return {
        "row_labels": row_names,
        "eci": _standard(eci).tolist(),
        "col_labels": col_names,
        "pci": _standard(pci).tolist(),
        "eigenvalues": eigenvalues[:n_eigenvalues].tolist(),
    }


def _target(totals: Mapping[Any, float] | None, names: list[str]) -> np.ndarray:
    """Each label's part of the whole. Equal if ``totals`` is not given."""
    if totals is None:
        return np.full(len(names), 1 / max(len(names), 1))
    given = {str(k): float(v) for k, v in dict(totals).items()}
    if given.keys() != set(names):
        raise ValueError("totals must be given for every label, and for no others")
    target = np.array([given[name] for name in names])
    if not ((target > 0) & np.isfinite(target)).all():
        raise ValueError("every total must be positive and finite")
    return target / target.sum()


def sinkhorn_scaling(
    rows: _Column,
    cols: _Column,
    row_totals: Mapping[Any, float] | None = None,
    col_totals: Mapping[Any, float] | None = None,
    tolerance: float = 1e-9,
    max_iterations: int = 10000,
) -> dict[str, Any]:
    """Scale rows and columns in turn, starting from equal weights, until both fit.

    Totals map each label to a number. Each side is scaled to add up to 1, and is
    equal if not given. ``largest_error`` is the largest relative error in a total.

    With equal totals, the weight of a link is proportional to its column's
    Complexity over its row's Fitness, from ``fitness_complexity``.

    Some networks cannot have the totals asked for. One where a row has too few
    links is an example. Then ``converged`` is false and the error stays large.
    """
    row_names, r, col_names, c = _links(rows, cols)
    row_target = _target(row_totals, row_names)
    col_target = _target(col_totals, col_names)
    weights = np.full(r.size, 1 / max(r.size, 1))
    error, iterations = (float("inf"), 0) if r.size else (0.0, 0)
    while error >= tolerance and iterations < max_iterations:
        weights = weights * (row_target / np.bincount(r, weights, len(row_names)))[r]
        weights = weights * (col_target / np.bincount(c, weights, len(col_names)))[c]
        # The columns fit exactly after the second step, so only rows can be wrong
        error = float(
            np.abs(np.bincount(r, weights, len(row_names)) / row_target - 1).max()
        )
        iterations += 1
    return {
        "weights": weights.tolist(),
        "largest_error": error,
        "iterations": iterations,
        "converged": error < tolerance,
    }


def bipartite_conductance(
    rows: _Column,
    cols: _Column,
    row_groups: Mapping[Any, Any],
    col_groups: Mapping[Any, Any],
) -> dict[str, float]:
    """Conductance of each group of rows and columns, from 0 for no links out to 1.

    The groups map each label to the name of its group. Conductance is the number of
    links that leave the group, over the number of link ends in the group or outside
    it, whichever is smaller. NaN for a group that holds every link end.
    """
    row_names, r, col_names, c = _links(rows, cols)
    ends = []
    for names, at, groups in ((row_names, r, row_groups), (col_names, c, col_groups)):
        given = {str(k): str(v) for k, v in dict(groups).items()}
        missing = [name for name in names if name not in given]
        if missing:
            raise ValueError(f"no group for {missing[:5]}")
        ends.append(np.array([given[name] for name in names], dtype=str)[at])
    row_end, col_end = ends
    found = {}
    for group in sorted({*row_end.tolist(), *col_end.tolist()}):
        out = int(((row_end == group) != (col_end == group)).sum())
        inside = int((row_end == group).sum() + (col_end == group).sum())
        smaller = min(inside, 2 * r.size - inside)
        found[group] = out / smaller if smaller else float("nan")
    return found
