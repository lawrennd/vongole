"""CIP-0013 wave 3: networks and correlation_table."""

from __future__ import annotations

import json
import math

import numpy as np
import pytest

from vongole.evidence.digest import _covered_sources
from vongole.functions import networks, series
from vongole.functions.networks import (
    bipartite_conductance,
    economic_complexity_index,
    filter_bipartite_support,
    fitness_complexity,
    revealed_comparative_advantage,
    sinkhorn_scaling,
)
from vongole.functions.series import correlation_table
from vongole.harness import run_restricted
from vongole.registry import get_registry
from vongole.seeds import load_seeds

NAN = float("nan")


def _as_links(matrix):
    r, c = np.nonzero(matrix)
    return [f"r{i:03}" for i in r], [f"c{i:03}" for i in c]


@pytest.fixture
def matrix():
    """Nested with noise, so that some rows have many links and others have few."""
    rng = np.random.default_rng(0)
    chance = 1 / (
        1 + np.exp(-(np.linspace(3, -2, 20)[:, None] + np.linspace(2, -2, 35)))
    )
    found = rng.random((20, 35)) < chance
    found[0], found[:, 0] = True, True
    return found


@pytest.fixture
def links(matrix):
    return _as_links(matrix)


# --- revealed_comparative_advantage ---


def test_rca_averages_one_when_weighted_by_share_of_trade():
    values = np.random.default_rng(0).uniform(0, 9, (4, 6))
    rows, cols = _as_links(np.ones((4, 6)))
    rca = np.reshape(revealed_comparative_advantage(rows, cols, values.ravel()), (4, 6))
    assert rca @ (values.sum(axis=0) / values.sum()) == pytest.approx(np.ones(4))
    assert rca[1, 2] == pytest.approx(
        values[1, 2] / values[1].sum() / (values[:, 2].sum() / values.sum())
    )


def test_rca_with_missing_and_zero_values():
    found = revealed_comparative_advantage(
        ["a", "a", "b", "b"], ["x", "y", "x", "y"], [1, None, 1, 2]
    )
    assert found[0] == pytest.approx(1 / (2 / 4)) and math.isnan(found[1])
    assert revealed_comparative_advantage(
        ["a", "b"], ["x", "x"], [0, 1]
    ) == pytest.approx([NAN, 1], nan_ok=True)


# --- filter_bipartite_support ---


def test_filter_keeps_the_largest_part_that_meets_both_limits(matrix, links):
    found = filter_bipartite_support(*links, 9, 9)
    kept = matrix.copy()
    for _ in range(60):
        kept[kept.sum(axis=1) < 9] = False
        kept[:, kept.sum(axis=0) < 9] = False
    assert (found["rows"], found["cols"]) == _as_links(kept)
    assert 0 < len(found["rows"]) < matrix.sum()
    again = filter_bipartite_support(found["rows"], found["cols"], 9, 9)
    assert again == {**found, "rounds": 0}


def test_filter_repeats_until_nothing_changes():
    # A chain: each round takes the end link, which leaves the next one short
    chain = ["a", "b", "b", "c", "c"], ["x", "x", "y", "y", "z"]
    block = [r for r in "pqr" for _ in "uvw"], [c for _ in "pqr" for c in "uvw"]
    found = filter_bipartite_support(chain[0] + block[0], chain[1] + block[1], 2, 2)
    assert (found["rows"], found["cols"]) == block and found["rounds"] > 1


def test_filter_can_leave_nothing():
    assert filter_bipartite_support(["a"], ["x"], 2, 1) == {
        "rows": [],
        "cols": [],
        "rounds": 1,
    }


# --- fitness_complexity ---


def test_fitness_is_a_fixed_point_with_a_mean_of_one(matrix, links):
    found = fitness_complexity(*links)
    f, q = np.array(found["fitness"]), np.array(found["complexity"])
    assert (
        found["converged"]
        and f.mean() == pytest.approx(1)
        and q.mean() == pytest.approx(1)
    )
    assert matrix @ q / (matrix @ q).mean() == pytest.approx(f, abs=1e-8)
    weakest = 1 / (matrix.T @ (1 / f))
    assert weakest / weakest.mean() == pytest.approx(q, abs=1e-8)


def test_scores_do_not_depend_on_the_order_of_links(links):
    mixed = np.random.default_rng(1).permutation(len(links[0]))
    turned = [[side[i] for i in mixed] for side in links]
    for function in (fitness_complexity, economic_complexity_index):
        a, b = function(*links), function(*turned)
        for key in a:
            assert a[key] == (
                b[key] if "labels" in key else pytest.approx(b[key], abs=1e-7)
            )


def test_fitness_says_when_it_has_not_converged(links):
    found = fitness_complexity(*links, max_iterations=3)
    assert (found["iterations"], found["converged"]) == (3, False)


# --- economic_complexity_index ---


def _projection(matrix):
    return (matrix / matrix.sum(axis=1)[:, None]) @ (matrix / matrix.sum(axis=0)).T


def test_eci_is_the_second_eigenvector_of_the_projection(matrix, links):
    found = economic_complexity_index(*links)
    projection, eci = _projection(matrix), np.array(found["eci"])
    values = np.sort(np.linalg.eigvals(projection).real)[::-1]
    assert found["eigenvalues"] == pytest.approx(values[:4]) and values[
        0
    ] == pytest.approx(1)
    assert eci.mean() == pytest.approx(0) and eci.std() == pytest.approx(1)
    # The index has had a constant added, which is part of the first eigenvector
    raw = eci - eci @ matrix.sum(axis=1) / matrix.sum()
    assert projection @ raw == pytest.approx(values[1] * raw)
    # An eigenvector from a symmetric solver does not pass, which was the earlier fault
    wrong = np.linalg.eigh(projection)[1][:, -2]
    wrong = wrong - wrong @ matrix.sum(axis=1) / matrix.sum()
    assert np.abs(projection @ wrong - values[1] * wrong).max() > 0.01


def test_pci_is_the_mean_eci_of_the_exporters(matrix, links):
    found = economic_complexity_index(*links)
    mean = matrix.T @ np.array(found["eci"]) / matrix.sum(axis=0)
    assert np.corrcoef(mean, found["pci"])[0, 1] == pytest.approx(1)
    assert np.corrcoef(found["eci"], matrix.sum(axis=1))[0, 1] > 0


def test_eci_separates_two_parts_that_share_nothing():
    block = np.zeros((6, 8))
    block[:4, :5] = block[4:, 5:] = 1
    found = economic_complexity_index(*_as_links(block))
    assert found["eigenvalues"][:2] == pytest.approx([1, 1])
    assert np.ptp(found["eci"][:4]) == pytest.approx(0, abs=1e-9)
    assert found["eci"][0] - found["eci"][5] > 1


def test_sign_of_eci_is_settled_when_every_row_has_the_same_links():
    rows, cols = list("aabbccdd"), list("wxwxxyyz")
    found = economic_complexity_index(rows, cols)
    assert found["eci"][0] > 0
    renamed = economic_complexity_index([{"a": "e"}.get(r, r) for r in rows], cols)
    assert renamed["row_labels"][0] == "b" and renamed["eci"][0] > 0


# --- sinkhorn_scaling ---


def test_sinkhorn_meets_the_totals(links):
    rows, cols = links
    rng = np.random.default_rng(0)
    # Totals that are possible, because some weights have them
    some = rng.uniform(1, 2, len(rows))
    totals = [{k: some[np.array(side) == k].sum() for k in set(side)} for side in links]
    found = sinkhorn_scaling(rows, cols, *totals)
    assert found["converged"] and min(found["weights"]) > 0
    for side, total in zip(links, totals, strict=True):
        for name, value in total.items():
            reached = sum(
                w for w, k in zip(found["weights"], side, strict=True) if k == name
            )
            assert reached == pytest.approx(value / some.sum(), rel=1e-7)


def test_equal_totals_give_complexity_over_fitness(links):
    found, scores = sinkhorn_scaling(*links), fitness_complexity(*links)
    f = dict(zip(scores["row_labels"], scores["fitness"], strict=True))
    q = dict(zip(scores["col_labels"], scores["complexity"], strict=True))
    expected = np.array([q[c] / f[r] for r, c in zip(*links, strict=True)])
    assert found["converged"]
    assert found["weights"] == pytest.approx(expected / expected.sum(), rel=1e-6)


def test_fitness_tends_to_zero_where_equal_totals_are_impossible():
    # Row b has a third of the total, but its one column takes only a quarter
    rows, cols = (
        ["a", "a", "a", "a", "b", "c", "c", "c"],
        ["w", "x", "y", "z", "w", "x", "y", "z"],
    )
    found = sinkhorn_scaling(rows, cols, max_iterations=500)
    assert not found["converged"] and found["largest_error"] > 0.2
    scores = fitness_complexity(rows, cols)
    assert scores["fitness"][1] < 1e-6 < scores["fitness"][0]


# --- bipartite_conductance ---


def test_conductance_counts_links_that_leave():
    rows, cols = ["a", "a", "b", "b"], ["x", "y", "y", "z"]
    sides = {"a": 1, "b": 2}, {"x": 1, "y": 1, "z": 2}
    # Group 1 has 2 + 3 link ends and group 2 has 3. One link crosses.
    assert bipartite_conductance(rows, cols, *sides) == pytest.approx(
        {"1": 1 / 3, "2": 1 / 3}
    )
    apart = {"x": 1, "y": 1, "z": 2}
    assert bipartite_conductance(
        ["a", "a", "b"], ["x", "y", "z"], {"a": 1, "b": 2}, apart
    ) == {"1": 0, "2": 0}
    assert math.isnan(bipartite_conductance(["a"], ["x"], {"a": 1}, {"x": 1})["1"])


# --- correlation_table ---


def test_correlations():
    rng = np.random.default_rng(0)
    a, b = rng.lognormal(size=30), rng.normal(size=30)
    b = b + np.log(a)
    (row,) = correlation_table({"a": a, "b": b})
    (logged,) = correlation_table({"a": np.log(a), "b": b})
    assert row["pearson"] == pytest.approx(np.corrcoef(a, b)[0, 1])
    assert (
        row["spearman"] == pytest.approx(logged["spearman"])
        and row["pearson"] != logged["pearson"]
    )
    (swapped,) = correlation_table({"b": b, "a": a})
    assert swapped["spearman"] == pytest.approx(row["spearman"])


def test_correlation_with_ties_gaps_and_constants():
    table = correlation_table(
        {"a": [1, 2, 2, 3, None], "b": [1, 3, 2, 4, 5], "c": [1, 1, 1, 1, math.inf]}
    )
    assert [(r["first"], r["second"], r["n"]) for r in table] == [
        ("a", "b", 4),
        ("a", "c", 4),
        ("b", "c", 4),
    ]
    assert table[0]["spearman"] == pytest.approx(
        np.corrcoef([1, 2.5, 2.5, 4], [1, 3, 2, 4])[0, 1]
    )
    assert math.isnan(table[1]["pearson"]) and math.isnan(table[1]["spearman"])


@pytest.mark.parametrize(
    ("call", "message"),
    [
        (lambda: fitness_complexity(["a"], ["x", "y"]), "lengths"),
        (lambda: economic_complexity_index(["a", "a"], ["x", "x"]), "more than once"),
        (lambda: economic_complexity_index(["a", "b"], ["x", "y"]), "at least 3"),
        (lambda: revealed_comparative_advantage(["a"], ["x"], [-1]), "negative"),
        (lambda: revealed_comparative_advantage(["a"], ["x"], [1, 2]), "lengths"),
        (lambda: sinkhorn_scaling(["a"], ["x"], {"b": 1}), "every label"),
        (lambda: sinkhorn_scaling(["a"], ["x"], {"a": 0}), "positive"),
        (lambda: bipartite_conductance(["a"], ["x"], {}, {"x": 1}), "no group"),
        (lambda: correlation_table({"a": [1], "b": [1, 2]}), "lengths"),
    ],
)
def test_functions_refuse_bad_input(call, message):
    with pytest.raises(ValueError, match=message):
        call()


def test_empty_networks():
    assert revealed_comparative_advantage([], [], []) == []
    assert filter_bipartite_support([], [], 1, 1)["rows"] == []
    assert fitness_complexity([], [])["converged"]
    assert sinkhorn_scaling([], [])["weights"] == []
    assert bipartite_conductance([], [], {}, {}) == {}


# --- admission ---


@pytest.mark.parametrize(
    ("name", "module"),
    [
        ("revealed_comparative_advantage", networks),
        ("filter_bipartite_support", networks),
        ("fitness_complexity", networks),
        ("economic_complexity_index", networks),
        ("sinkhorn_scaling", networks),
        ("bipartite_conductance", networks),
        ("correlation_table", series),
    ],
)
def test_admitted_and_independent(name, module):
    """Changing one family must not make the evidence of another stale."""
    load_seeds()
    entry = get_registry()[name]
    assert entry.spec.effect == "pure"
    assert entry.highest_evidence_level() == "L1"
    assert list(_covered_sources(module.__name__)) == [module.__name__]


def test_runs_under_the_restricted_profile(links):
    rows, cols = links
    found = run_restricted("economic_complexity_index", rows=rows, cols=cols).output
    json.dumps(found, allow_nan=False)
    assert found == economic_complexity_index(rows, cols)
    table = run_restricted("correlation_table", columns={"p": [1, 2], "q": [4, 3]})
    assert table.output[0]["pearson"] == pytest.approx(-1)
