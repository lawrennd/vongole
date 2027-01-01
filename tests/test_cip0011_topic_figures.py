"""CIP-0011: topic and cluster charts, and the grain functions that draw them.

``tests/goldens/topic_figures.json`` holds the output of the same builders in
``referia.util.plotly_figures``, on made-up inputs.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import numpy as np
import pytest

from vongole.evidence.digest import _covered_sources
from vongole.functions import grain
from vongole.functions.grain import figures, topic_figures
from vongole.functions.grain.topic_figures import (
    _clip_label,
    _pca_scores,
    cluster_dendrogram_plotly_spec,
    cluster_pca_plotly_spec,
    local_uq_plotly_spec,
    proposed_split_plotly_spec,
)
from vongole.harness import make_restricted_compute
from vongole.registry import get_registry
from vongole.seeds import load_seeds

GOLDEN = json.loads(
    (Path(__file__).parent / "goldens" / "topic_figures.json").read_text(
        encoding="utf-8"
    )
)
ARRAYS = {"embeddings", "responsibilities", "parent_mass", "distances"}


def _assert_same(got: Any, expected: Any, where: str = "spec") -> None:
    """Text and structure exactly, numbers within rounding."""
    if isinstance(expected, dict):
        assert isinstance(got, dict) and got.keys() == expected.keys(), where
        for key in expected:
            _assert_same(got[key], expected[key], f"{where}.{key}")
    elif isinstance(expected, list):
        assert isinstance(got, list) and len(got) == len(expected), where
        for i, (g, e) in enumerate(zip(got, expected)):
            _assert_same(g, e, f"{where}[{i}]")
    elif isinstance(expected, float):
        assert got == pytest.approx(expected, abs=1e-9), where
    else:
        assert got == expected and type(got) is type(expected), where


def _arrays(inputs: dict[str, Any]) -> dict[str, Any]:
    return {k: np.asarray(v, float) if k in ARRAYS else v for k, v in inputs.items()}


@pytest.mark.parametrize("case", GOLDEN["cases"], ids=lambda c: c["builder"])
def test_builder_matches_referia(case):
    got = getattr(topic_figures, case["builder"])(**_arrays(case["inputs"]))
    assert got is not None
    json.dumps(got, allow_nan=False)
    _assert_same(got, case["spec"])


def test_goldens_cover_every_builder():
    assert {c["builder"] for c in GOLDEN["cases"]} == set(topic_figures.__all__)


# --- Inputs that cannot be drawn ---

X = np.random.default_rng(0).normal(size=(12, 4))
R = np.eye(2)[np.arange(12) % 2]
FIT = {
    "mu": X.mean(0).tolist(),
    "U_q": np.eye(4)[:, :2].tolist(),
    "lambdas_q": [1.0, 0.5],
}


def _with_nan(a: np.ndarray) -> np.ndarray:
    out = a.copy()
    out[0, 0] = np.nan
    return out


@pytest.mark.parametrize("builder", [local_uq_plotly_spec, cluster_pca_plotly_spec])
@pytest.mark.parametrize(
    ("embeddings", "responsibilities", "focus"),
    [
        (X[:1], R[:1], 0),
        (X, R[:5], 0),
        (X[:, 0], R, 0),
        (_with_nan(X), R, 0),
        (X, _with_nan(R), 0),
        (X, R, 2),
        (X, R, -1),
    ],
)
def test_topic_chart_that_cannot_be_drawn(builder, embeddings, responsibilities, focus):
    assert builder(embeddings, responsibilities, focus=focus) is None


@pytest.mark.parametrize(
    ("embeddings", "mass", "children"),
    [
        (X[:1], np.ones(1), [FIT]),
        (X, np.ones(5), [FIT]),
        (X, np.ones(12), []),
        (_with_nan(X), np.ones(12), [FIT]),
        (X, np.full(12, np.nan), [FIT]),
    ],
)
def test_split_that_cannot_be_drawn(embeddings, mass, children):
    assert (
        proposed_split_plotly_spec(
            embeddings,
            parent_mass=mass,
            parent_component_fit=FIT,
            child_component_fits=children,
        )
        is None
    )


@pytest.mark.parametrize("builder", ["local", "split"])
def test_no_plane_gives_no_chart(monkeypatch, builder):
    monkeypatch.setattr(topic_figures, "component_local_plane", lambda *a, **k: None)
    if builder == "local":
        assert local_uq_plotly_spec(X, R, focus=0) is None
    else:
        assert _split() is None


@pytest.mark.parametrize("builder", ["local", "split"])
def test_plane_that_is_not_finite_gives_no_chart(monkeypatch, builder):
    plane = (np.full(4, np.nan), np.eye(4)[:, :2], np.ones(2), 2)
    monkeypatch.setattr(topic_figures, "component_local_plane", lambda *a, **k: plane)
    if builder == "local":
        assert local_uq_plotly_spec(X, R, focus=0) is None
    else:
        assert _split() is None


def _split(**kwargs: Any) -> dict[str, Any] | None:
    return proposed_split_plotly_spec(
        X,
        parent_mass=np.ones(12),
        parent_component_fit=FIT,
        child_component_fits=[FIT, FIT],
        **kwargs,
    )


@pytest.mark.parametrize(
    ("children", "distances", "n"),
    [
        (np.empty((0, 2)), [], None),
        ([[0, 1, 2]], [1.0], None),
        ([[0, 1]], [1.0, 2.0], None),
        ([[0, 9]], [1.0], None),
    ],
)
def test_dendrogram_that_cannot_be_drawn(children, distances, n):
    assert cluster_dendrogram_plotly_spec(children, distances, n=n) is None


# --- Details the fixture does not reach ---


def test_phrases_default_and_short_lists_are_padded():
    for builder in (local_uq_plotly_spec, cluster_pca_plotly_spec):
        spec = builder(X, R, focus=0)
        texts = {t for trace in spec["data"] for t in trace.get("text", [])}
        assert "phrase 0" in texts
    spec = cluster_pca_plotly_spec(X, R, phrases=["only one"])
    assert sorted({t for trace in spec["data"] for t in trace["text"]}) == [
        "only one",
        "—",
    ]
    points = _split(phrases=["only one"])["data"][0]
    assert points["text"] == ["only one"] + ["—"] * 11


def test_split_ignores_responsibilities_of_the_wrong_length():
    points = _split(responsibilities=R[:3])["data"][0]
    assert points["customdata"][0] == {
        "topic": "",
        "phrase": "phrase 0",
        "responsibilities": {},
    }


def test_split_without_labels_numbers_the_children():
    names = [t["name"] for t in _split()["data"]]
    assert names[-4:] == ["child 0", "child 0 μ", "child 1", "child 1 μ"]


def test_topic_without_points_has_no_cluster_trace():
    hard = np.zeros((12, 3))
    hard[:, 0] = 1.0
    assert [t["name"] for t in cluster_pca_plotly_spec(X, hard)["data"]] == ["T0"]


@pytest.mark.parametrize(
    ("text", "n", "expected"),
    [
        ("short", 28, "short"),
        ("a  spaced\nlabel", 28, "a spaced label"),
        ("a label that is too long", 10, "a label t…"),
        (
            "«A long parent topic name» → (unnamed 1)",
            28,
            "«A long parent…→ (unnamed 1)",
        ),
        ("«A long parent» → (unnamed 1)", 15, "«A long parent…"),
    ],
)
def test_clip_label(text, n, expected):
    got = _clip_label(text, n)
    assert got == expected and len(got) <= n


@pytest.mark.parametrize(("n", "d"), [(12, 4), (30, 200), (64, 1536)])
def test_pca_scores_match_exact_sklearn(n, d):
    decomposition = pytest.importorskip("sklearn.decomposition")
    data = np.random.default_rng(n).normal(size=(n, d)) * np.linspace(1.0, 0.2, d)
    expected = decomposition.PCA(n_components=2, svd_solver="full").fit_transform(data)
    np.testing.assert_allclose(_pca_scores(data, 2), expected, atol=1e-10)


# --- The functions that pages call ---


def _drawn(out: dict[str, Any], keys: list[str]) -> None:
    assert set(keys) <= set(out["uq_by_topic"])
    for spec in (out["uq_spec"], *out["uq_by_topic"].values()):
        assert spec["data"]


CLOUDS = (
    np.random.default_rng(3).normal(scale=0.3, size=(24, 5))
    + np.eye(5)[np.arange(24) % 2] * 3
)
PHRASES = [f"made-up phrase {i}" for i in range(24)]


@pytest.mark.parametrize("method", ["mppca", "kmeans", "agglomerative"])
@pytest.mark.parametrize("fit", [grain.subject_grain_fit, grain.subject_grain_reset])
def test_fit_and_reset_draw_every_chart(fit, method):
    pytest.importorskip("sklearn")
    out = fit(CLOUDS, phrases=PHRASES, cluster_method=method, n_clusters=3, sigma2=0.05)
    _drawn(out, out["topic_keys"])
    assert ("_dendrogram" in out["uq_by_topic"]) == (method == "agglomerative")


def _propose() -> tuple[dict[str, Any], dict[str, Any]]:
    before = grain.subject_grain_fit(CLOUDS, phrases=PHRASES, sigma2=0.05)
    names = ("responsibilities", "topic_labels", "topic_parent", "focus_topic")
    after = grain.subject_grain_propose_split(
        CLOUDS,
        phrases=PHRASES,
        sigma2=0.05,
        topic_keys_existing=before["topic_keys"],
        uq_spec=before["uq_spec"],
        uq_by_topic=before["uq_by_topic"],
        **{k: before[k] for k in names},
    )
    return before, after


def test_propose_draws_the_split_then_confirm_draws_each_topic():
    _, after = _propose()
    _drawn(after, after["topic_keys"])
    assert after["uq_spec"]["layout"]["title"]["text"].startswith("Proposed split of")
    assert len(after["topic_keys"]) == 2

    sealed = grain.subject_grain_confirm_split(after["pending_proposal"])
    _drawn(sealed, after["topic_keys"])
    assert "Proposed split" not in sealed["uq_spec"]["layout"]["title"]["text"]


@pytest.mark.parametrize("saved_empty", [False, True])
def test_undo_restores_the_charts(saved_empty):
    before, after = _propose()
    undo = dict(after["split_undo"])
    if saved_empty:
        undo |= {
            "uq_spec": {},
            "uq_by_topic": {key: {} for key in before["topic_keys"]},
        }
    out = grain.subject_grain_undo_split(
        undo, embeddings=CLOUDS, phrases=PHRASES, sigma2=0.05
    )
    _assert_same(out["uq_by_topic"], before["uq_by_topic"])
    _assert_same(out["uq_spec"], before["uq_spec"])


def test_reset_returns_every_field_the_page_stores():
    # The fields of the Reset button on the study pages.
    fields = {
        "responsibilities",
        "uq_by_topic",
        "uq_spec",
        "topic_keys",
        "topic_labels",
        "topic_parent",
        "topic_tree",
        "focus_topic",
        "pending_proposal",
        "split_undo",
        "selected_phrase",
    }
    load_seeds()
    run = make_restricted_compute().gcf_("subject_grain_reset", data=None)
    out = run(None, args={"embeddings": CLOUDS, "phrases": PHRASES, "sigma2": 0.05})
    assert set(out) == fields
    assert out["selected_phrase"] == ""
    assert out["pending_proposal"] is None and out["split_undo"] is None
    assert set(get_registry()["subject_grain_reset"].spec.outputs) == fields


# --- What depends on what ---


def test_vq_functions_do_not_depend_on_mppca():
    covered = _covered_sources("vongole.functions.grain.vq")
    assert "vongole.functions.grain.figures" in covered
    assert not [m for m in covered if "mppca" in m or m.endswith("topic_figures")]


def test_charts_do_not_depend_on_an_llm_client():
    covered = _covered_sources("vongole.functions.grain.topic_figures")
    assert not [m for m in covered if m.endswith((".llm", ".naming"))]


def test_placeholders_are_gone():
    assert not [name for name in topic_figures.__all__ if hasattr(figures, name)]


def test_empty_charts_fail_admission():
    load_seeds()
    for name in ("fit", "seed_fit", "reset", "propose_split", "undo_split"):
        spec = get_registry()[f"subject_grain_{name}"].spec
        (drawn,) = [p for p in spec.properties if p.name == "charts_drawn"]
        good = {"data": [{}]}
        record = {"topic_keys": ["T0"], "uq_spec": good, "uq_by_topic": {"T0": good}}
        assert drawn.check(out=record)
        assert not drawn.check(out={**record, "uq_spec": {}})
        assert not drawn.check(out={**record, "uq_by_topic": {"T0": {}}})
        assert not drawn.check(out={**record, "uq_by_topic": {}})
