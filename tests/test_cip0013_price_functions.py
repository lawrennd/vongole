"""CIP-0013 wave 4: price_frontier, log_linear_trend and step_series_figure."""

from __future__ import annotations

import datetime
import itertools
import json
import math

import numpy as np
import pytest

from vongole.evidence.digest import _covered_sources
from vongole.functions import charts, series
from vongole.functions.charts import step_series_figure
from vongole.functions.series import log_linear_trend, price_frontier
from vongole.harness import run_restricted
from vongole.registry import get_registry
from vongole.seeds import load_seeds

DATES = ["2024-01-01", "2024-03-01", "2024-02-01", "2024-03-01", "2024-05-01"]


def _every(days: int, n: int, start: str = "2023-01-01") -> list[str]:
    first = datetime.date.fromisoformat(start)
    return [(first + datetime.timedelta(days=days * i)).isoformat() for i in range(n)]


# --- price_frontier ---


def test_frontier_is_the_cheapest_so_far():
    found = price_frontier(DATES, [10, 4, 12, 3, 5])
    assert found == {"frontier": [10, 3, 10, 3, 3], "falls": [0, 3]}


def test_frontier_never_rises_and_is_never_above_the_price():
    rng = np.random.default_rng(1)
    dates, prices = _every(3, 200), rng.lognormal(size=200)
    found = price_frontier(dates, prices)["frontier"]
    assert all(b <= a for a, b in itertools.pairwise(found))
    assert all(f <= p for f, p in zip(found, prices, strict=True))
    assert found == np.minimum.accumulate(prices).tolist()


def test_frontier_does_not_depend_on_the_order_of_the_entries():
    rng = np.random.default_rng(2)
    dates, prices = np.array(_every(1, 30) * 2), rng.lognormal(size=60)
    order = rng.permutation(60)
    first, second = (
        price_frontier(dates, prices),
        price_frontier(dates[order], prices[order]),
    )
    assert np.array(first["frontier"])[order].tolist() == second["frontier"]
    assert first["falls"] == [int(order[i]) for i in second["falls"]]


def test_an_equal_price_is_not_a_fall():
    assert price_frontier(_every(1, 3), [2, 2, 1])["falls"] == [0, 2]


def test_missing_prices_are_skipped_and_never_zero():
    found = price_frontier(_every(1, 4), [None, 5, math.nan, 4])
    assert math.isnan(found["frontier"][0]) and found["frontier"][1:] == [5, 5, 4]
    assert found["falls"] == [1, 3]
    assert price_frontier([], []) == {"frontier": [], "falls": []}


@pytest.mark.parametrize("prices", [[1, -1], [1, math.inf], [1]])
def test_frontier_refuses_impossible_prices_and_lengths(prices):
    with pytest.raises(ValueError):
        price_frontier(_every(1, 2), prices)


# --- log_linear_trend ---


def test_trend_recovers_a_known_rate():
    dates = _every(91, 9)
    years = np.arange(9) * 91 / 365.25
    found = log_linear_trend(dates, 7 * 0.1**years)
    assert found["fold_change"] == pytest.approx(0.1)
    assert found["slope"] == pytest.approx(-1)
    assert found["start_value"] == pytest.approx(7)
    assert found["r_squared"] == pytest.approx(1)
    assert (found["start"], found["n"]) == ("2023-01-01", 9)


def test_trend_matches_numpy_on_scattered_points():
    rng = np.random.default_rng(3)
    dates, values = _every(40, 12), rng.lognormal(size=12)
    years = np.arange(12) * 40 / 365.25
    slope, intercept = np.polyfit(years, np.log10(values), 1)
    found = log_linear_trend(dates, values)
    assert found["slope"] == pytest.approx(slope)
    assert found["start_value"] == pytest.approx(10**intercept)
    assert found["r_squared"] == pytest.approx(
        np.corrcoef(years, np.log10(values))[0, 1] ** 2
    )


def test_trend_does_not_depend_on_units_or_order():
    dates, values = _every(40, 6), np.array([9, 5, 6, 2, 1, 1.5])
    found = log_linear_trend(dates, values)
    assert log_linear_trend(dates, values * 1000)["slope"] == pytest.approx(
        found["slope"]
    )
    assert log_linear_trend(dates[::-1], values[::-1])["slope"] == pytest.approx(
        found["slope"]
    )


def test_trend_without_enough_dates_is_missing():
    assert math.isnan(log_linear_trend(["2024-01-01"] * 2, [1, 2])["slope"])
    assert math.isnan(log_linear_trend(_every(9, 3), [1, None, None])["fold_change"])
    assert log_linear_trend([], [])["start"] is None
    flat = log_linear_trend(_every(9, 3), [2, 2, 2])
    assert flat["fold_change"] == pytest.approx(1) and math.isnan(flat["r_squared"])


@pytest.mark.parametrize("values", [[1, 0], [1, -2], [1, math.inf], [1]])
def test_trend_refuses_values_without_a_logarithm(values):
    with pytest.raises(ValueError):
        log_linear_trend(_every(1, 2), values)


# --- step_series_figure ---


def test_steps_show_the_values_and_hold_the_last():
    series = {
        "a": {"x": ["2024-01-01", "2024-02-01"], "y": [3, 1], "labels": ["p", "q"]}
    }
    found = step_series_figure(
        series, colours={"a": "#111111"}, end="2024-06-01", log_y=True
    )
    (trace,) = found["data"]
    assert trace["x"] == ["2024-01-01", "2024-02-01", "2024-06-01"] and trace["y"] == [
        3,
        1,
        1,
    ]
    assert trace["line"]["shape"] == "hv" and trace["marker"]["size"][-1] == 0
    assert found["layout"]["yaxis"]["type"] == "log"
    json.dumps(found, allow_nan=False)


def test_steps_leave_out_what_cannot_be_shown():
    series = {"a": {"x": [1, 2, 3], "y": [0, None, 2]}, "b": {"x": [1], "y": [None]}}
    assert [t["x"] for t in step_series_figure(series, log_y=True)["data"]] == [[3]]
    assert [t["x"] for t in step_series_figure(series)["data"]] == [[1, 3]]
    assert step_series_figure({}) is None
    with pytest.raises(ValueError, match="2 x, 1 y"):
        step_series_figure({"a": {"x": [1, 2], "y": [1]}})


def test_names_take_the_place_of_the_legend():
    series = {n: {"x": [1, 2], "y": [2, 1], "labels": ["p", "q"]} for n in "ab"}
    plain, named = (
        step_series_figure(series),
        step_series_figure(series, show_names=True),
    )
    assert plain["layout"]["showlegend"] and not named["layout"]["showlegend"]
    assert named["data"][1]["text"] == ["b", ""] and named["data"][1]["hovertext"] == [
        "p",
        "q",
    ]


def test_steps_end_by_number_or_by_date():
    figure = step_series_figure({"a": {"x": np.array([8, 9]), "y": [2, 1]}}, end=10)
    assert figure["data"][0]["x"] == [8, 9, 10]
    json.dumps(figure, allow_nan=False)
    dated = {"a": {"x": ["2024-01-01", "2024-02-01"], "y": [2, 1]}}
    assert len(step_series_figure(dated, end="2024-02-01")["data"][0]["x"]) == 2


def test_trend_lines_are_dashed_and_skip_missing_points():
    figure = step_series_figure(
        {"a": {"x": [1, 2], "y": [2, 1]}},
        trends={"fit": {"x": [1, 2, 3], "y": [2, None, 1]}},
    )
    line = figure["data"][1]
    assert (line["x"], line["y"], line["line"]["dash"]) == ([1, 3], [2, 1], "dash")
    assert figure["layout"]["showlegend"]


# --- admission ---


@pytest.mark.parametrize(
    ("name", "module"),
    [
        ("price_frontier", series),
        ("log_linear_trend", series),
        ("step_series_figure", charts),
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
    dates = ["2000-01-01", "2004-01-01"]
    found = run_restricted("price_frontier", dates=dates, prices=[3, 1]).output
    assert found == {"frontier": [3, 1], "falls": [0, 1]}
    trend = run_restricted("log_linear_trend", dates=dates, values=[1e4, 1]).output
    assert trend["fold_change"] == pytest.approx(0.1)
    steps = {"a": {"x": dates, "y": [3, 1]}}
    figure = run_restricted("step_series_figure", series=steps).output
    assert figure["data"][0]["y"] == [3, 1]
