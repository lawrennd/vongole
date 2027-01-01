"""Positions of points in a plane (CIP-0013)."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

import numpy as np

# Reference points are on a line if their spread across it is below this
# fraction of their spread along it.
_LINE_TOLERANCE = 1e-9


def _floats(values: Sequence[Any] | np.ndarray) -> np.ndarray:
    """A one-dimensional array, with None as NaN."""
    return np.array([np.nan if v is None else v for v in values], dtype=float)


def trilaterate_points(
    distances: Sequence[Any] | np.ndarray,
    reference_x: Sequence[Any] | np.ndarray,
    reference_y: Sequence[Any] | np.ndarray,
) -> dict[str, float | int]:
    """Find a point in a plane from its distances to known reference points.

    Reference ``i`` gives ``d_i^2 = (x - x_i)^2 + (y - y_i)^2``. Subtracting the
    average of these equations removes the squares of ``x`` and ``y``, and leaves
    linear equations to solve by least squares. The order of the references does
    not matter.

    With exact distances the point is exact. Otherwise it fits the equations
    above, in squared distance, so it can differ slightly from the point with the
    smallest ``rmse``.

    Returns ``x``, ``y``, ``rmse`` and ``n_references``. ``rmse`` compares the
    distances from the point found with those given. References with a missing
    value (None or NaN) are skipped. Raises an error if those left are on a line,
    because the position then has two answers.
    """
    d, xs, ys = _floats(distances), _floats(reference_x), _floats(reference_y)
    if not d.shape == xs.shape == ys.shape:
        raise ValueError(
            f"lengths differ: {d.size} distances, {xs.size} x and {ys.size} y"
        )
    present = ~(np.isnan(d) | np.isnan(xs) | np.isnan(ys))
    d, points = d[present], np.column_stack([xs, ys])[present]
    if not (np.isfinite(d).all() and np.isfinite(points).all()):
        raise ValueError("a distance or a reference point is infinite")
    if (d < 0).any():
        raise ValueError("a distance is negative")

    line = "needs at least three reference points that are not on a line"
    if d.size < 3:
        raise ValueError(f"{line}, got {d.size}")
    centre = points.mean(axis=0)
    offsets = points - centre
    along, across = np.linalg.svd(offsets, compute_uv=False)
    if across <= _LINE_TOLERANCE * along:
        raise ValueError(line)

    known = (offsets**2).sum(axis=1) - d**2
    solution, *_ = np.linalg.lstsq(2 * offsets, known - known.mean(), rcond=None)
    misfit = np.hypot(*(offsets - solution).T) - d
    x, y = centre + solution
    return {
        "x": float(x),
        "y": float(y),
        "rmse": float(np.sqrt(np.mean(misfit**2))),
        "n_references": int(d.size),
    }
