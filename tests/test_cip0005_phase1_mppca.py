"""CIP-0005 Phase 1: golden equivalence + L2 core properties.

Drift policy
------------
Goldens in ``tests/goldens/mppca_phase1.npz`` were captured from pre-split
``origin/main`` (monolithic ``grain/mppca.py``) on fixed ``X`` / seeds.
Post-split outputs must match bit-for-bit. If numerics drift, **stop** —
do not fix forward; diagnose the split or revert.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest

from vongole.functions.grain.mppca import (
    MPPCAFit,
    fit_from_responsibilities,
    fit_weighted_ppca,
    mppca_fit,
    propose_split,
)

GOLDEN = Path(__file__).parent / "goldens" / "mppca_phase1.npz"


@pytest.fixture(scope="module")
def golden():
    if not GOLDEN.is_file():
        pytest.fail(f"missing golden fixture {GOLDEN}")
    return np.load(GOLDEN)


def _l2_rows(X: np.ndarray) -> np.ndarray:
    X = np.asarray(X, dtype=float)
    return X / np.linalg.norm(X, axis=1, keepdims=True)


def _random_embeddings(n: int, d: int, seed: int) -> np.ndarray:
    rng = np.random.default_rng(seed)
    return _l2_rows(rng.normal(size=(n, d)))


# ---------------------------------------------------------------------------
# Golden equivalence (behaviour-preserving split)
# ---------------------------------------------------------------------------


def test_golden_mppca_fit_bitwise(golden):
    X = golden["X"]
    fit = mppca_fit(X, k=3, sigma2=0.02, seed=7, max_iter=25)
    assert isinstance(fit, MPPCAFit)
    d = fit.to_dict()
    assert np.array_equal(d["responsibilities"], golden["fit_R"])
    assert np.array_equal(d["means"], golden["fit_means"])
    assert np.array_equal(d["pi"], golden["fit_pi"])
    assert d["n_iter"] == int(golden["fit_n_iter"][0])
    assert bool(d["collapsed"]) == bool(golden["fit_collapsed"][0])
    assert np.array_equal(
        np.stack([c["mu"] for c in d["component_fits"]]), golden["fit_cf_mu"]
    )


def test_golden_fit_from_responsibilities_bitwise(golden):
    X = golden["X"]
    fit2 = fit_from_responsibilities(
        X, golden["R_soft"], sigma2=0.02, seed=7, max_iter=10
    ).to_dict()
    assert np.array_equal(fit2["responsibilities"], golden["fit2_R"])
    assert np.array_equal(fit2["means"], golden["fit2_means"])
    assert np.array_equal(fit2["pi"], golden["fit2_pi"])
    assert np.array_equal(
        np.stack([c["mu"] for c in fit2["component_fits"]]), golden["fit2_cf_mu"]
    )


def test_golden_propose_split_bitwise(golden):
    X = golden["X"]
    fit = mppca_fit(X, k=3, sigma2=0.02, seed=7, max_iter=25)
    out = propose_split(X, fit, topic_id=0, seed=3, max_iter=15, n_restarts=4)
    assert np.array_equal(out["fit"]["responsibilities"], golden["split_R"])
    assert np.array_equal(out["fit"]["means"], golden["split_means"])
    assert np.array_equal(out["fit"]["pi"], golden["split_pi"])
    assert np.array_equal(out["child_responsibilities"], golden["split_child_R"])
    assert list(out["dirty"]) == [int(x) for x in golden["split_dirty"]]


# ---------------------------------------------------------------------------
# L2 core properties (CIP-0005 Layer 1 list)
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("seed", [0, 1, 11])
@pytest.mark.parametrize("k", [1, 2, 3])
def test_l2_row_stochastic_and_pi_mean(seed, k):
    X = _random_embeddings(36, 10, seed)
    fit = mppca_fit(X, k=k, sigma2=0.015, seed=seed, max_iter=30)
    R = fit.responsibilities
    assert R.shape == (X.shape[0], k)
    assert np.allclose(R.sum(axis=1), 1.0, atol=1e-10)
    assert np.allclose(fit.pi.sum(), 1.0, atol=1e-10)
    assert np.allclose(fit.pi, R.mean(axis=0), atol=1e-10)


def test_l2_em_ll_nondecreasing():
    X = _random_embeddings(40, 8, seed=5)
    fit = mppca_fit(
        X, k=3, sigma2=0.02, seed=5, max_iter=40, collect_ll_history=True
    )
    hist = fit.ll_history
    assert len(hist) >= 1
    diffs = np.diff(np.asarray(hist, dtype=float))
    assert np.all(diffs >= -1e-9), f"LL decreased: {hist}"


def test_l2_seed_determinism_bitwise():
    X = _random_embeddings(32, 9, seed=9)
    a = mppca_fit(X, k=3, sigma2=0.02, seed=19, max_iter=25).to_dict()
    b = mppca_fit(X, k=3, sigma2=0.02, seed=19, max_iter=25).to_dict()
    assert np.array_equal(a["responsibilities"], b["responsibilities"])
    assert np.array_equal(a["means"], b["means"])
    assert np.array_equal(a["pi"], b["pi"])
    for ca, cb in zip(a["component_fits"], b["component_fits"]):
        assert np.array_equal(ca["mu"], cb["mu"])
        assert np.array_equal(ca["U_q"], cb["U_q"])
        assert np.array_equal(ca["lambdas_q"], cb["lambdas_q"])


def test_l2_k1_matches_weighted_ppca_subspace():
    X = _random_embeddings(50, 12, seed=3)
    fit = mppca_fit(X, k=1, sigma2=0.01, seed=3, max_iter=5)
    cf = fit.components[0]
    weights = np.ones(X.shape[0], dtype=float)
    lead = fit_weighted_ppca(X, weights, sigma2=0.01, seed=3)
    # Align sign ambiguity column-wise.
    U_fit = np.asarray(cf.U_q).copy()
    U_lead = np.asarray(lead["U_q"]).copy()
    assert U_fit.shape == U_lead.shape
    q = U_fit.shape[1]
    for j in range(q):
        if float(U_fit[:, j] @ U_lead[:, j]) < 0:
            U_lead[:, j] *= -1
    assert np.allclose(U_fit, U_lead, atol=1e-8)
    assert np.allclose(cf.mu, lead["mu"], atol=1e-8)


def test_l2_propose_split_mass_conservation():
    X = _random_embeddings(45, 10, seed=8)
    fit = mppca_fit(X, k=2, sigma2=0.02, seed=8, max_iter=20)
    parent = 1
    R_before = fit.responsibilities.copy()
    out = propose_split(X, fit, topic_id=parent, seed=2, max_iter=12, n_restarts=4)
    child_R = out["child_responsibilities"]
    n_children = child_R.shape[1]
    assert np.allclose(child_R.sum(axis=1), R_before[:, parent], atol=1e-9)
    R_after = np.asarray(out["fit"]["responsibilities"])
    # Other parent columns (shifted after insert) keep prior mass.
    # Columns left of parent unchanged; columns right of parent block match.
    assert np.allclose(R_after[:, :parent], R_before[:, :parent], atol=1e-9)
    right_before = R_before[:, parent + 1 :]
    right_after = R_after[:, parent + n_children :]
    assert np.allclose(right_after, right_before, atol=1e-9)
    # Soft child mass in the locked fit equals child_responsibilities
    # (max_iter=0 path); rows still sum to 1.
    assert np.allclose(R_after.sum(axis=1), 1.0, atol=1e-9)


def test_l2_fit_from_responsibilities_max_iter0_fixed_point():
    X = _random_embeddings(30, 8, seed=4)
    base = mppca_fit(X, k=2, sigma2=0.02, seed=4, max_iter=15)
    R = base.responsibilities
    a = fit_from_responsibilities(X, R, sigma2=0.02, seed=4, max_iter=0)
    b = fit_from_responsibilities(
        X, a.responsibilities, sigma2=0.02, seed=4, max_iter=0
    )
    assert np.array_equal(a.responsibilities, R)
    assert np.array_equal(a.responsibilities, b.responsibilities)
    assert np.allclose(a.means, b.means, atol=1e-12)
    assert np.allclose(a.pi, b.pi, atol=1e-12)
    for ca, cb in zip(a.components, b.components):
        assert np.allclose(ca.mu, cb.mu, atol=1e-12)
        assert np.allclose(ca.U_q, cb.U_q, atol=1e-12)
