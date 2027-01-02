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


def _points(
    name: str, given: Mapping[str, Sequence[Any] | np.ndarray], log_y: bool
) -> list[tuple[Any, float, str]]:
    """The x, y and label of each point that can be drawn."""
    x = [v.item() if isinstance(v, np.generic) else v for v in given["x"]]
    y = _floats(given["y"]).tolist()
    labels = [str(v) for v in given.get("labels", [""] * len(x))]
    if not len(x) == len(y) == len(labels):
        raise ValueError(f"{name} has {len(x)} x, {len(y)} y and {len(labels)} labels")
    return [
        point
        for point in zip(x, y, labels, strict=True)
        if np.isfinite(point[1]) and (point[1] > 0 or not log_y)
    ]


def step_series_figure(
    series: Mapping[str, Mapping[str, Sequence[Any] | np.ndarray]],
    colours: Mapping[str, str] | None = None,
    trends: Mapping[str, Mapping[str, Sequence[Any] | np.ndarray]] | None = None,
    end: Any = None,
    show_labels: bool = False,
    show_names: bool = False,
    log_y: bool = False,
    title: str = "",
    x_title: str = "",
    y_title: str = "",
) -> dict[str, Any] | None:
    """Values that hold until the next one, as steps.

    ``series`` maps a name to its ``x`` and ``y``, in order, and its ``labels`` if any.
    ``x`` and ``end`` are numbers, or dates as ISO text. The last value holds until
    ``end`` if that is given. ``trends`` maps a name to the ``x`` and ``y`` of a dashed
    line.

    Labels appear on hover, and are also printed if ``show_labels``. ``show_names``
    prints each series' name where it starts, instead of a legend.

    Points with a missing value, or that a logarithmic axis cannot show, are left out.
    Returns None if no series has anything to draw.
    """
    colours = dict(colours or {})
    traces = []
    for name, given in dict(series).items():
        points = _points(name, given, log_y)
        if not points:
            continue
        sizes = [8] * len(points)
        if end is not None and end > points[-1][0]:
            points.append((end, points[-1][1], ""))
            sizes.append(0)
        labels = [label for _, _, label in points]
        printed = labels if show_labels else [""] * len(points)
        if show_names:
            printed = [f"{name} {printed[0]}".strip(), *printed[1:]]
        colour = colours.get(name, _GREY)
        traces.append(
            {
                "type": "scatter",
                "mode": "lines+markers+text" if any(printed) else "lines+markers",
                "name": str(name),
                "x": [x for x, _, _ in points],
                "y": [y for _, y, _ in points],
                "text": printed,
                "hovertext": labels,
                "textposition": "top right",
                "textfont": {"size": 10},
                "line": {"shape": "hv", "width": 2, "color": colour},
                "marker": {
                    "size": sizes,
                    "color": colour,
                    "opacity": 1,
                    "line": {"width": 0},
                },
                "hovertemplate": (
                    "%{hovertext}<br>%{x}, %{y:.3g}<extra>%{fullData.name}</extra>"
                ),
            }
        )
    if not traces:
        return None
    for name, line in dict(trends or {}).items():
        points = _points(name, line, log_y)
        traces.append(
            {
                "type": "scatter",
                "mode": "lines",
                "name": str(name),
                "x": [x for x, _, _ in points],
                "y": [y for _, y, _ in points],
                "line": {"dash": "dash", "width": 2, "color": colours.get(name, _GREY)},
                "hoverinfo": "skip",
            }
        )
    return {
        "data": traces,
        "layout": {
            "title": {"text": title},
            "xaxis": {"title": {"text": x_title}, "automargin": True},
            "yaxis": {
                "title": {"text": y_title},
                **({"type": "log", "dtick": "D2"} if log_y else {"type": "linear"}),
                "automargin": True,
            },
            "showlegend": len(traces) > 1 and not show_names,
            "legend": {"orientation": "h", "y": 1.02, "yanchor": "bottom", "x": 0},
            "hovermode": "closest",
        },
    }
