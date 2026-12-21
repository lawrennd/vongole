"""CIP-000C: ``ppca_coverage_walk`` ported from referia and admitted."""

from __future__ import annotations

import json

import numpy as np
import pytest

from vongole.functions.grain import ppca_coverage_walk
from vongole.functions.grain.ppca_walk import PPCA_WALK_FIELDS


def _planted(n_per=20, d=16, k=3, seed=0):
    rng = np.random.default_rng(seed)
    X, R = [], []
    for j in range(k):
        mu = rng.normal(size=d) * 2.0
        X.append(mu + 0.2 * rng.normal(size=(n_per, d)))
        r = np.zeros((n_per, k))
        r[:, j] = 1.0
        R.append(r)
    return np.vstack(X), np.vstack(R)


def test_walk_shapes_and_coverage_md():
    X, R = _planted()
    out = ppca_coverage_walk(
        X, R, sigma2=0.04, vq_walk_frames=6, vq_walk_subspace=4
    )
    assert tuple(out) == PPCA_WALK_FIELDS
    spec = json.loads(out["ppca_walk_spec"])
    assert len(spec["frames"]) == 6
    assert len(spec["data"][0]["x"]) == 60
    assert len(spec["data"][1]["x"]) == 3
    assert 0.0 <= out["ppca_coverage_mean"] <= 1.0
    assert "lens 2" in out["ppca_coverage_md"] and "95%" in out["ppca_coverage_md"]


def test_tight_components_cover_well():
    X, R = _planted()
    out = ppca_coverage_walk(
        X, R, sigma2=0.04, vq_walk_frames=8, vq_walk_subspace=6
    )
    assert out["ppca_coverage_mean"] > 0.7


def test_mismatched_R_raises():
    X, _ = _planted()
    with pytest.raises(ValueError, match="must be"):
        ppca_coverage_walk(X, np.ones((5, 2)))


def test_labels_name_the_lenses():
    X, R = _planted()
    out = ppca_coverage_walk(
        X,
        R,
        topic_keys=["a", "b", "c"],
        topic_labels={"a": "alpha", "b": "beta"},
        sigma2=0.04,
        vq_walk_frames=3,
        vq_walk_subspace=4,
    )
    md = out["ppca_coverage_md"]
    assert "alpha" in md and "beta" in md and "| c |" in md


def test_unfitted_inputs_give_blank_outputs():
    for emb, resp in [
        (None, None),
        ("", ""),
        ([], []),
        (np.zeros((0, 4)), np.zeros((0, 2))),
    ]:
        out = ppca_coverage_walk(emb, resp)
        assert out["ppca_walk_spec"] == ""
        assert out["ppca_coverage_md"] == ""
        assert np.isnan(out["ppca_coverage_mean"])


def test_admitted_deterministic_and_resolves_under_restricted(monkeypatch):
    import vongole.seeds as seeds_mod
    from vongole.harness import run_restricted
    from vongole.registry import clear_registry, get_registry
    from vongole.seeds import load_seeds

    monkeypatch.delenv("VONGOLE_REVERIFY_L1", raising=False)
    clear_registry()
    seeds_mod._SEEDS_LOADED = False
    try:
        load_seeds()
        entry = get_registry()["ppca_coverage_walk"]
        assert entry.spec.effect == "pure"
        assert set(entry.spec.outputs) == set(PPCA_WALK_FIELDS)
        assert entry.highest_evidence_level() == "L1"

        X, R = _planted(n_per=8, d=6, k=3, seed=2)
        kwargs = dict(
            codebook_embeddings=X.tolist(),
            responsibilities=R.tolist(),
            sigma2=0.04,
            vq_walk_frames=4,
            vq_walk_subspace=3,
            seed=5,
        )
        first = run_restricted("ppca_coverage_walk", **kwargs).output
        second = run_restricted("ppca_coverage_walk", **kwargs).output
        assert first == second
        assert first["ppca_walk_spec"] != ""
        arr = run_restricted(
            "ppca_coverage_walk",
            **{
                **kwargs,
                "codebook_embeddings": X,
                "responsibilities": R,
            },
        ).output
        assert arr == first
    finally:
        clear_registry()
        seeds_mod._SEEDS_LOADED = False
