"""CIP-0013 wave 1: mean_last_n, trilaterate_points and scatter_figure."""

from __future__ import annotations

import json
import math

import numpy as np
import pytest

from vongole.evidence.digest import _covered_sources
from vongole.functions import charts, geometry, series
from vongole.functions.charts import scatter_figure
from vongole.functions.geometry import trilaterate_points
from vongole.functions.series import mean_last_n
from vongole.harness import run_restricted
from vongole.registry import get_registry
from vongole.seeds import load_seeds

NAN = float("nan")


# --- mean_last_n ---


def test_mean_last_n_takes_the_latest_values_in_any_order():
    rng = np.random.default_rng(0)
    values, years = rng.normal(size=9), np.arange(2000, 2009)
    for _ in range(5):
        mixed = rng.permutation(9)
        assert mean_last_n(values[mixed], years[mixed], 4) == pytest.approx(
            values[-4:].mean()
        )


def test_mean_last_n_skips_missing_values():
    assert mean_last_n([1, 2, None, NAN], [1, 2, 3, 4], 2) == 1.5
    # A place in the order is needed only for values that are present
    assert mean_last_n([1, None], [1, None], 1) == 1


def test_mean_last_n_with_few_or_no_values():
    assert mean_last_n([5, 7], [1, 2], 3) == 6
    assert math.isnan(mean_last_n([None], [1]))
    assert math.isnan(mean_last_n([], []))


def test_mean_last_n_refuses_a_tie_only_at_the_cut():
    with pytest.raises(ValueError, match="different ways"):
        mean_last_n([1, 2, 3], [2000, 2001, 2001], 1)
    assert mean_last_n([1, 2, 3], [2000, 2001, 2001], 2) == 2.5
    assert mean_last_n([1, 2], [2001, 2001], 2) == 1.5


@pytest.mark.parametrize(
    ("values", "order", "n", "message"),
    [
        ([1, 2], [1], 1, "length"),
        ([1], [1], 0, "at least 1"),
        ([1], [None], 1, "no place"),
    ],
)
def test_mean_last_n_refuses_bad_input(values, order, n, message):
    with pytest.raises(ValueError, match=message):
        mean_last_n(values, order, n)


# --- trilaterate_points ---


def _from_first_reference(d, xs, ys):
    """The earlier code, which takes every equation from the first one."""
    right = (d[1:] ** 2 - d[0] ** 2) - (xs[1:] ** 2 - xs[0] ** 2)
    right -= ys[1:] ** 2 - ys[0] ** 2
    left = np.column_stack([-2 * (xs[1:] - xs[0]), -2 * (ys[1:] - ys[0])])
    return np.linalg.lstsq(left, right, rcond=None)[0]


def _position(found):
    return found["x"], found["y"]


@pytest.mark.parametrize("seed", range(5))
def test_trilaterate_points_recovers_a_known_point(seed):
    rng = np.random.default_rng(seed)
    xs, ys, point = rng.normal(size=12), rng.normal(size=12), rng.normal(size=2)
    d = np.hypot(xs - point[0], ys - point[1])
    found = trilaterate_points(d, xs, ys)
    assert _position(found) == pytest.approx(tuple(point))
    assert found["rmse"] == pytest.approx(0, abs=1e-9)
    assert _position(found) == pytest.approx(tuple(_from_first_reference(d, xs, ys)))


def test_trilaterate_points_does_not_depend_on_the_order():
    rng = np.random.default_rng(0)
    xs, ys = rng.normal(size=(2, 30))
    d = np.hypot(xs - 2, ys - 1) + rng.normal(scale=0.1, size=30)
    found = trilaterate_points(d, xs, ys)
    earlier = []
    for _ in range(20):
        mixed = rng.permutation(30)
        again = trilaterate_points(d[mixed], xs[mixed], ys[mixed])
        assert again == pytest.approx(found, abs=1e-12)
        earlier.append(_from_first_reference(d[mixed], xs[mixed], ys[mixed]))
    # The data are inexact enough for the order to matter to the earlier code
    assert np.ptp(earlier, axis=0).min() > 0.05


def test_trilaterate_points_moves_with_the_map():
    d, xs, ys = [5.3, 4.1, 2.8, 3.2], np.array([0, 3, 0, 6]), np.array([0, 0, 4, 5])
    here = trilaterate_points(d, xs, ys)
    there = trilaterate_points(d, xs + 100, ys - 50)
    assert there["x"] - here["x"] == pytest.approx(100)
    assert there["y"] - here["y"] == pytest.approx(-50)
    assert there["rmse"] == pytest.approx(here["rmse"])


def test_trilaterate_points_skips_missing_references():
    found = trilaterate_points(
        [5, 4, 3, None, 1, 1], [0, 3, 0, 9, NAN, 9], [0, 0, 4, 9, 9, None]
    )
    assert _position(found) == pytest.approx((3, 4))
    assert found["n_references"] == 3


@pytest.mark.parametrize(
    ("d", "xs", "ys", "message"),
    [
        ([1, 1, 1], [0, 1, 2], [0, 1, 2], "line"),
        ([1, 1, 1], [0.1, 0.2, 0.7], [0.3, 0.6, 2.1], "line"),
        ([1, 1, 1], [2, 2, 2], [3, 3, 3], "line"),
        ([1, 1, None], [0, 1, 0], [0, 0, 1], "got 2"),
        ([], [], [], "got 0"),
        ([1, 1, -1], [0, 1, 0], [0, 0, 1], "negative"),
        ([1, 1, math.inf], [0, 1, 0], [0, 0, 1], "infinite"),
        ([1, 1], [0, 1, 0], [0, 0, 1], "lengths differ"),
    ],
)
def test_trilaterate_points_refuses_bad_input(d, xs, ys, message):
    with pytest.raises(ValueError, match=message):
        trilaterate_points(d, xs, ys)


# --- scatter_figure ---


def test_scatter_figure_draws_points_in_their_groups():
    figure = scatter_figure(
        np.array([1.0, 2.0, 3.0, NAN, math.inf]),
        [1, 2, 3, 4, 5],
        ["a", "b", "c", "d", "e"],
        ["p", "q", "p", "q", "q"],
        colours={"q": "#123456", "unused": "#000000"},
        symbols={"p": "square"},
        show_labels=["a"],
        title="T",
        x_title="X",
        y_title="Y",
    )
    assert json.loads(json.dumps(figure, allow_nan=False)) == figure
    q, p = figure["data"]
    assert (q["name"], q["x"], q["y"], q["hovertext"]) == ("q", [2], [2], ["b"])
    assert (p["name"], p["x"], p["y"], p["hovertext"]) == (
        "p",
        [1, 3],
        [1, 3],
        ["a", "c"],
    )
    assert (q["text"], p["text"]) == ([""], ["a", ""])
    assert (q["marker"]["color"], q["marker"]["symbol"]) == ("#123456", "circle")
    assert (p["marker"]["color"], p["marker"]["symbol"]) == ("#888888", "square")
    layout = figure["layout"]
    titles = [layout[key]["title"]["text"] for key in ("xaxis", "yaxis")]
    assert [layout["title"]["text"], *titles] == ["T", "X", "Y"]


def test_scatter_figure_with_nothing_to_draw_is_none():
    assert scatter_figure([], [], [], []) is None
    assert scatter_figure([None], [1], ["a"], ["p"]) is None


def test_scatter_figure_refuses_different_lengths():
    with pytest.raises(ValueError, match="lengths differ"):
        scatter_figure([1, 2], [1, 2], ["a"], ["p", "p"])


# --- admission ---


@pytest.mark.parametrize(
    ("name", "module"),
    [
        ("mean_last_n", series),
        ("trilaterate_points", geometry),
        ("scatter_figure", charts),
    ],
)
def test_admitted_and_independent(name, module):
    """Changing one family must not make the evidence of another stale."""
    load_seeds()
    entry = get_registry()[name]
    assert entry.spec.effect == "pure"
    assert entry.highest_evidence_level() == "L1"
    assert list(_covered_sources(module.__name__)) == [module.__name__]


def test_runs_under_the_restricted_profile():
    result = run_restricted("mean_last_n", values=[1, 2, 3], order=[1, 2, 3], n=2)
    assert result.output == 2.5
