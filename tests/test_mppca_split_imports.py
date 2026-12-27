"""Regression tests for names lost when grain/mppca became a subpackage."""

import numpy as np

from vongole.functions.grain.mppca.diagnostics import example_phrases_for_soft_topics
from vongole.functions.grain.mppca.geometry import component_local_plane


def test_example_phrases_returns_ranked_examples_with_stable_key():
    phrases = ["low", "high", "mid"]
    resp = np.array([[0.5, 0.5], [0.9, 0.1], [0.7, 0.3]])

    units = example_phrases_for_soft_topics(phrases, resp)
    again = example_phrases_for_soft_topics(phrases, resp)

    assert [u["cluster"] for u in units] == [0, 1]
    assert units[0]["examples"] == ["high", "mid", "low"]
    assert units[1]["examples"] == ["low"]
    assert units[0]["key"].startswith("0|")
    assert [u["key"] for u in units] == [u["key"] for u in again]


def test_component_local_plane_pads_when_no_component_fit():
    rng = np.random.default_rng(0)
    # Most variance lies along the first two axes.
    X = rng.normal(size=(200, 5)) * np.array([5.0, 3.0, 0.1, 0.1, 0.1])

    plane = component_local_plane(X, np.ones(200), None, q_viz=2)

    assert plane is not None
    mu, U, scales, q_model = plane
    assert q_model == 0
    np.testing.assert_allclose(mu, X.mean(axis=0))
    np.testing.assert_allclose(U.T @ U, np.eye(2), atol=1e-10)
    assert np.linalg.norm(U[2:]) < 0.1
    assert scales[0] > scales[1] > 1.0
