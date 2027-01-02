"""Plotly figures from arrays (CIP-0013).

Each builder returns a ``{data, layout}`` dictionary that can be saved as JSON, or
None if there is nothing to draw. ``plotly`` is not imported.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

import numpy as np

_GREY = "#888888"


def _floats(values: Sequence[Any] | np.ndarray) -> np.ndarray:
    """A one-dimensional array, with None as NaN."""
    return np.array([np.nan if v is None else v for v in values], dtype=float)


def scatter_figure(
    x: Sequence[Any] | np.ndarray,
    y: Sequence[Any] | np.ndarray,
    labels: Sequence[Any],
    groups: Sequence[Any],
    colours: Mapping[str, str] | None = None,
    symbols: Mapping[str, str] | None = None,
    show_labels: Sequence[Any] | None = None,
    title: str = "",
    x_title: str = "",
    y_title: str = "",
) -> dict[str, Any] | None:
    """Labelled points, with one trace for each group.

    Every label appears on hover, and those in ``show_labels`` are also printed.
    ``colours`` and ``symbols`` are by group. A group without one is a grey circle.

    Groups are drawn in the order of ``colours``, so that later ones lie on top,
    and then in order of appearance. Points with a missing or infinite coordinate
    are left out.
    """
    xs, ys = _floats(x), _floats(y)
    names, kinds = [str(v) for v in labels], [str(v) for v in groups]
    if not xs.size == ys.size == len(names) == len(kinds):
        raise ValueError(
            f"lengths differ: {xs.size} x, {ys.size} y, {len(names)} labels "
            f"and {len(kinds)} groups"
        )
    colours, symbols = dict(colours or {}), dict(symbols or {})
    printed = {str(v) for v in show_labels or ()}
    drawable = np.isfinite(xs) & np.isfinite(ys)

    traces = []
    for group in dict.fromkeys([*colours, *kinds]):
        rows = [i for i, kind in enumerate(kinds) if kind == group and drawable[i]]
        if not rows:
            continue
        colour = colours.get(group, _GREY)
        traces.append(
            {
                "type": "scatter",
                "mode": "markers+text",
                "name": group,
                "x": [float(xs[i]) for i in rows],
                "y": [float(ys[i]) for i in rows],
                "text": [names[i] if names[i] in printed else "" for i in rows],
                "textposition": "top center",
                "textfont": {"size": 10, "color": colour},
                "hovertext": [names[i] for i in rows],
                "hovertemplate": (
                    "%{hovertext}<br>%{x:.2f}, %{y:.2f}<extra>%{fullData.name}</extra>"
                ),
                "marker": {
                    "color": colour,
                    "symbol": symbols.get(group, "circle"),
                    "size": 8,
                },
            }
        )
    if not traces:
        return None
    return {
        "data": traces,
        "layout": {
            "title": {"text": title},
            "xaxis": {"title": {"text": x_title}, "zeroline": True},
            "yaxis": {"title": {"text": y_title}, "zeroline": True},
            "legend": {"orientation": "h", "y": -0.15},
            "hovermode": "closest",
        },
    }


def grouped_bar_figure(
    categories: Sequence[Any] | np.ndarray,
    series: Mapping[str, Sequence[Any] | np.ndarray],
    colours: Mapping[str, str] | None = None,
    horizontal: bool = False,
    show_values: bool = False,
    title: str = "",
    value_title: str = "",
) -> dict[str, Any] | None:
    """``series`` maps a name to one value for each category.

    Categories run from left to right, or from top to bottom if ``horizontal``.
    Missing values have no bar. Returns None if there is nothing to draw.
    """
    names = [str(c) for c in categories]
    if len(set(names)) < len(names):
        raise ValueError("a category appears more than once")
    colours = dict(colours or {})

    traces = []
    drawn: list[float] = []
    for name, given in dict(series).items():
        values = [np.nan if v is None else float(v) for v in given]
        if len(values) != len(names):
            raise ValueError(
                f"{name} has {len(values)} values for {len(names)} categories"
            )
        rows = [i for i, value in enumerate(values) if np.isfinite(value)]
        if not rows:
            continue
        at, size = [names[i] for i in rows], [values[i] for i in rows]
        point = "%{y}<br>%{x:.2f}" if horizontal else "%{x}<br>%{y:.2f}"
        trace = {
            "type": "bar",
            "name": str(name),
            "orientation": "h" if horizontal else "v",
            "x": size if horizontal else at,
            "y": at if horizontal else size,
            "marker": {"color": colours.get(name, _GREY)},
            "hovertemplate": point + "<extra>%{fullData.name}</extra>",
        }
        if show_values:
            trace["texttemplate"] = "%{x:.2f}" if horizontal else "%{y:.2f}"
            trace["textposition"] = "outside"
        traces.append(trace)
        drawn += size
    if not traces:
        return None

    category_axis: dict[str, Any] = {
        "type": "category",
        "categoryorder": "array",
        "categoryarray": names,
        "automargin": True,
    }
    if horizontal:
        category_axis["autorange"] = "reversed"
    value_axis: dict[str, Any] = {
        "title": {"text": value_title},
        "zeroline": True,
        "automargin": True,
    }
    if show_values:
        # Labels sit outside the bars, and plotly does not leave room for them
        low, high = min(0.0, *drawn), max(0.0, *drawn)
        room = 0.15 * (high - low)
        if room:
            value_axis["range"] = [
                low - room if low < 0 else 0.0,
                high + room if high > 0 else 0.0,
            ]
    return {
        "data": traces,
        "layout": {
            "title": {"text": title},
            "barmode": "group",
            "bargap": 0.3,
            "bargroupgap": 0.08,
            "xaxis": value_axis if horizontal else category_axis,
            "yaxis": category_axis if horizontal else value_axis,
            "showlegend": len(traces) > 1,
            "legend": {"orientation": "h", "y": 1.02, "yanchor": "bottom", "x": 0},
        },
    }
