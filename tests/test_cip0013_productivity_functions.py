"""CIP-0013 wave 2: growth accounting and grouped_bar_figure."""

from __future__ import annotations

import itertools
import json
import math

import numpy as np
import pytest

from vongole.evidence.digest import _covered_sources
from vongole.functions import charts, growth
from vongole.functions.charts import grouped_bar_figure
from vongole.functions.growth import (
    chained_residual_growth,
    growth_contributions,
    growth_rate,
    residual_growth,
    shapley_growth_gap,
    weighted_mean,
)
from vongole.harness import run_restricted
from vongole.registry import get_registry
from vongole.seeds import load_seeds

NAN = float("nan")


@pytest.fixture
def economy():
    """Output and hours at the start and end, for five industries in two economies."""
    return np.random.default_rng(0).uniform(1, 5, size=(8, 5))


def test_growth_rate_compounds_back_to_the_end():
    rate = growth_rate(50, 80, 19)
    assert 50 * (1 + rate) ** 19 == pytest.approx(80)
    assert growth_rate([1, 2], [2, 2], 1) == [1, 0]


def test_growth_rate_is_nan_without_two_positive_levels():
    found = growth_rate([1, 0, None, -1, 1, 1], [None, 1, 1, 1, 0, math.inf], 3)
    assert all(math.isnan(v) for v in found)
    assert math.isnan(growth_rate(None, 1, 3))


def test_weighted_mean():
    assert weighted_mean([1, 2, 6], [1, 1, 1]) == 3
    assert weighted_mean([1, 4], [2, 1]) == pytest.approx(
        weighted_mean([1, 4], [200, 100])
    )
    assert weighted_mean([1, None, NAN, 5], [1, 9, 9, None]) == 1
    assert math.isnan(weighted_mean([None], [1])) and math.isnan(
        weighted_mean([1], [0])
    )


def _parts(output_start, output_end, hours_start, hours_end):
    return {
        "productivity_start": output_start / hours_start,
        "productivity_end": output_end / hours_end,
        "total_start": output_start.sum() / hours_start.sum(),
        "total_end": output_end.sum() / hours_end.sum(),
        "years": 7,
    }


def test_endpoint_contributions_add_up_only_with_shares_of_hours(economy):
    o0, o1, h0, h1 = economy[:4]
    parts = _parts(o0, o1, h0, h1)
    total = growth_rate(parts["total_start"], parts["total_end"], 7)
    by_hours = growth_contributions(
        h0 / h0.sum(), h1 / h1.sum(), method="endpoints", **parts
    )
    assert sum(by_hours) == pytest.approx(total)

    # Two industries with equal hours. Output per hour quadruples in one of them.
    o0, o1, hours = np.array([1, 1]), np.array([4, 1]), np.array([1, 1])
    parts = _parts(o0, o1, hours, hours)
    total = growth_rate(parts["total_start"], parts["total_end"], 7)
    by_output = growth_contributions(o0 / 2, o1 / 5, method="endpoints", **parts)
    assert sum(by_output) > 1.5 * total


def test_share_times_growth_contributions():
    found = growth_contributions(
        [0.2, 0.8, 0.5], [0.4, 0.6, 0.5], [1, 1, None], [2, 1, 1], 1, 2, 1
    )
    assert found[:2] == pytest.approx([0.3, 0]) and math.isnan(found[2])


def test_residual_growth_leaves_the_rest(economy):
    o0, o1, h0, h1 = economy[:4]
    totals = (o0.sum(), o1.sum(), h0.sum(), h1.sum())
    rest = growth_rate(o0[2:].sum() / h0[2:].sum(), o1[2:].sum() / h1[2:].sum(), 7)
    assert residual_growth(*totals, o0[:2], o1[:2], h0[:2], h1[:2], 7) == pytest.approx(
        rest
    )
    everything = growth_rate(o0.sum() / h0.sum(), o1.sum() / h1.sum(), 7)
    assert residual_growth(*totals, [], [], [], [], 7) == pytest.approx(everything)
    assert math.isnan(residual_growth(*totals, [None], [1], [1], [1], 7))
    assert math.isnan(residual_growth(*totals, o0, o1, h0, h1, 7))


@pytest.fixture
def chained():
    """Three industries over eight years. The total's growth each year is their average,
    weighted by value, so its volumes do not add up."""
    output, hours, value = np.random.default_rng(1).uniform(1, 2, size=(3, 3, 8))
    share = value / value.sum(axis=0)
    growth = ((share[:, 1:] + share[:, :-1]) / 2 * np.diff(np.log(output))).sum(axis=0)
    total = 100 * np.exp(np.concatenate([[0], growth.cumsum()]))
    return (total, hours.sum(axis=0), value.sum(axis=0)), (output, hours, value)


def test_chained_residual_growth_leaves_the_rest(chained):
    totals, (output, hours, value) = chained
    rest = growth_rate(output[2, 0] / hours[2, 0], output[2, -1] / hours[2, -1], 7)
    assert chained_residual_growth(
        *totals, output[:2], hours[:2], value[:2]
    ) == pytest.approx(rest)
    everything = growth_rate(
        totals[0][0] / totals[1][0], totals[0][-1] / totals[1][-1], 7
    )
    assert chained_residual_growth(*totals, [], [], []) == pytest.approx(everything)


def test_only_chained_residual_growth_ignores_the_reference_year(chained):
    (total, all_hours, all_value), (output, hours, value) = chained

    def both(excluded):
        ends = (total[0], total[-1], all_hours[0], all_hours[-1])
        parts = (excluded[:, 0], excluded[:, -1], hours[:2, 0], hours[:2, -1])
        return (
            chained_residual_growth(
                total, all_hours, all_value, excluded, hours[:2], value[:2]
            ),
            residual_growth(*ends, *parts, 7),
        )

    # Another reference year multiplies each series by a constant
    (chain, subtracted), (chain_again, subtracted_again) = (
        both(output[:2]),
        both(output[:2] * [[20], [5]]),
    )
    assert chain_again == pytest.approx(chain)
    assert abs(subtracted_again - subtracted) > 0.001


def test_chained_residual_growth_without_an_answer(chained):
    totals, parts = chained
    assert math.isnan(chained_residual_growth(*totals, *parts))  # Nothing is left
    gap = [[None, *parts[0][0][1:]]]
    assert math.isnan(chained_residual_growth(*totals, gap, parts[1][:1], parts[2][:1]))
    with pytest.raises(ValueError, match="lengths"):
        chained_residual_growth(*totals, parts[0][:1, 1:], parts[1][:1], parts[2][:1])
    with pytest.raises(ValueError, match="lengths"):
        chained_residual_growth(*totals, parts[0][:2], parts[1][:1], parts[2][:1])
    with pytest.raises(ValueError, match="two years"):
        chained_residual_growth([1], [1], [1], [], [], [])


def _shapley_by_order(levels, years):
    """The definition: an industry's average effect over every order of arrival."""

    def value(group):
        if not group:
            return 0
        o0, o1, h0, h1, p0, p1, k0, k1 = levels[:, list(group)].sum(axis=1)
        return growth_rate(o0 / h0, o1 / h1, years) - growth_rate(
            p0 / k0, p1 / k1, years
        )

    orders = list(itertools.permutations(range(levels.shape[1])))
    share = np.zeros(levels.shape[1])
    for order in orders:
        for i, industry in enumerate(order):
            share[industry] += value(order[: i + 1]) - value(order[:i])
    return share / len(orders)


def test_shapley_matches_its_definition_and_adds_up(economy):
    found = shapley_growth_gap(*economy, 7)
    assert found == pytest.approx(_shapley_by_order(economy, 7))
    o0, o1, h0, h1, p0, p1, k0, k1 = economy.sum(axis=1)
    gap = growth_rate(o0 / h0, o1 / h1, 7) - growth_rate(p0 / k0, p1 / k1, 7)
    assert sum(found) == pytest.approx(gap)


def test_shapley_changes_sign_when_the_economies_swap(economy):
    swapped = shapley_growth_gap(*economy[4:], *economy[:4], 7)
    assert swapped == pytest.approx([-v for v in shapley_growth_gap(*economy, 7)])
    assert shapley_growth_gap(*economy[:4], *economy[:4], 7) == [0] * 5


def test_shapley_does_not_depend_on_the_order_of_industries(economy):
    assert shapley_growth_gap(*economy[:, ::-1], 7)[::-1] == pytest.approx(
        shapley_growth_gap(*economy, 7)
    )


@pytest.mark.parametrize("bad", [0, -1, NAN, math.inf])
def test_shapley_refuses_levels_it_cannot_use(economy, bad):
    economy[3, 1] = bad
    with pytest.raises(ValueError, match="positive"):
        shapley_growth_gap(*economy, 7)


def test_functions_refuse_bad_input(economy):
    with pytest.raises(ValueError, match="at most 22"):
        shapley_growth_gap(*np.ones((8, 23)), 7)
    with pytest.raises(ValueError, match="lengths"):
        growth_rate([1, 2], [1], 7)
    with pytest.raises(ValueError, match="lengths"):
        weighted_mean([1, 2], [1])
    with pytest.raises(ValueError, match="years"):
        growth_rate(1, 2, 0)
    with pytest.raises(ValueError, match="negative"):
        weighted_mean([1, 2], [1, -1])
    with pytest.raises(ValueError, match="method"):
        growth_contributions([1], [1], [1], [1], 1, 2, 1, method="other")


@pytest.mark.parametrize("horizontal", [False, True])
def test_bar_figure_draws_each_value_once(horizontal):
    figure = grouped_bar_figure(
        ["a", "b"],
        {"p": [1, None], "q": [2, NAN], "r": [3, 4], "none": [None, None]},
        horizontal=horizontal,
    )
    json.dumps(figure, allow_nan=False)
    at, size = ("y", "x") if horizontal else ("x", "y")
    drawn = {
        (t["name"], c, v)
        for t in figure["data"]
        for c, v in zip(t[at], t[size], strict=True)
    }
    assert drawn == {("p", "a", 1), ("q", "a", 2), ("r", "a", 3), ("r", "b", 4)}


@pytest.mark.parametrize("horizontal", [True, False])
def test_bar_figure_leaves_room_for_labels_only_beyond_bars(horizontal):
    def axis(values):
        figure = grouped_bar_figure(
            ["a", "b"], {"p": values}, horizontal=horizontal, show_values=True
        )
        return figure["layout"]["xaxis" if horizontal else "yaxis"].get("range")

    assert axis([-2, 3]) == pytest.approx([-2.75, 3.75])
    assert axis([1, 2]) == pytest.approx([0, 2.3])
    assert axis([-1, -2]) == pytest.approx([-2.3, 0])
    assert axis([0, 0]) is None


def test_bar_figure_with_nothing_to_draw_is_none():
    assert grouped_bar_figure([], {}) is None
    assert grouped_bar_figure(["a"], {"p": [None]}) is None
    with pytest.raises(ValueError, match="2 values for 1"):
        grouped_bar_figure(["a"], {"p": [1, 2]})


# --- admission ---


@pytest.mark.parametrize(
    ("name", "module"),
    [
        ("growth_rate", growth),
        ("weighted_mean", growth),
        ("growth_contributions", growth),
        ("residual_growth", growth),
        ("chained_residual_growth", growth),
        ("shapley_growth_gap", growth),
        ("grouped_bar_figure", charts),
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
    number = run_restricted("growth_rate", start=1.0, end=4.0, years=2.0)
    assert number.output == pytest.approx(1)
    several = run_restricted("growth_rate", start=[1, 1], end=[4, 9], years=2.0)
    assert several.output == pytest.approx([1, 2])
