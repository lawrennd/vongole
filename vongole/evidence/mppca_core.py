"""Property checks behind the L2 gate ``mppca-core-properties`` (CIP-0005).

Regenerating evidence runs these checks, and so does the test suite. They live in
the package, not in ``tests/``, because the built wheel does not contain ``tests/``.

A failed check raises ``AssertionError`` explicitly. ``assert`` statements would be
removed by ``python -O``, and the checks would then always pass.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from functools import partial

import numpy as np

# Core functions are looked up on the module when a check runs.
from vongole.functions.grain import mppca


def _require(condition: object, message: str) -> None:
    if not condition:
        raise AssertionError(message)


def _random_embeddings(n: int, d: int, seed: int) -> np.ndarray:
    """Random rows of unit length."""
    X = np.random.default_rng(seed).normal(size=(n, d))
    return X / np.linalg.norm(X, axis=1, keepdims=True)


def check_row_stochastic_and_pi_mean(*, seed: int, k: int) -> None:
    X = _random_embeddings(36, 10, seed)
    fit = mppca.mppca_fit(X, k=k, sigma2=0.015, seed=seed, max_iter=30)
    R = fit.responsibilities
    _require(R.shape == (X.shape[0], k), f"R has shape {R.shape}")
    _require(np.allclose(R.sum(axis=1), 1.0, atol=1e-10), "rows of R do not sum to 1")
    _require(np.allclose(fit.pi.sum(), 1.0, atol=1e-10), "pi does not sum to 1")
    _require(
        np.allclose(fit.pi, R.mean(axis=0), atol=1e-10), "pi is not the mean of R"
    )


def check_em_ll_nondecreasing() -> None:
    X = _random_embeddings(40, 8, seed=5)
    fit = mppca.mppca_fit(
        X, k=3, sigma2=0.02, seed=5, max_iter=40, collect_ll_history=True
    )
    hist = fit.ll_history
    _require(len(hist) >= 1, "no log-likelihood history")
    diffs = np.diff(np.asarray(hist, dtype=float))
    _require(np.all(diffs >= -1e-9), f"log-likelihood decreased: {hist}")


def check_seed_determinism_bitwise() -> None:
    X = _random_embeddings(32, 9, seed=9)
    a = mppca.mppca_fit(X, k=3, sigma2=0.02, seed=19, max_iter=25).to_dict()
    b = mppca.mppca_fit(X, k=3, sigma2=0.02, seed=19, max_iter=25).to_dict()
    for key in ("responsibilities", "means", "pi"):
        _require(np.array_equal(a[key], b[key]), f"{key} differs between runs")
    for ca, cb in zip(a["component_fits"], b["component_fits"], strict=True):
        for key in ("mu", "U_q", "lambdas_q"):
            _require(
                np.array_equal(ca[key], cb[key]),
                f"component {key} differs between runs",
            )


def check_k1_matches_weighted_ppca_subspace() -> None:
    X = _random_embeddings(50, 12, seed=3)
    fit = mppca.mppca_fit(X, k=1, sigma2=0.01, seed=3, max_iter=5)
    cf = fit.components[0]
    weights = np.ones(X.shape[0], dtype=float)
    lead = mppca.fit_weighted_ppca(X, weights, sigma2=0.01, seed=3)
    U_fit = np.asarray(cf.U_q).copy()
    U_lead = np.asarray(lead["U_q"]).copy()
    _require(U_fit.shape == U_lead.shape, "subspaces differ in shape")
    # The sign of each direction is arbitrary.
    for j in range(U_fit.shape[1]):
        if float(U_fit[:, j] @ U_lead[:, j]) < 0:
            U_lead[:, j] *= -1
    _require(np.allclose(U_fit, U_lead, atol=1e-8), "subspaces differ")
    _require(np.allclose(cf.mu, lead["mu"], atol=1e-8), "means differ")


def check_propose_split_mass_conservation() -> None:
    X = _random_embeddings(45, 10, seed=8)
    fit = mppca.mppca_fit(X, k=2, sigma2=0.02, seed=8, max_iter=20)
    parent = 1
    R_before = fit.responsibilities.copy()
    out = mppca.propose_split(
        X,
        # ty: annotated as a dict, but an MPPCAFit is accepted too.
        fit,  # ty: ignore[invalid-argument-type]
        topic_id=parent,
        seed=2,
        max_iter=12,
        n_restarts=4,
    )
    child_R = out["child_responsibilities"]
    n_children = child_R.shape[1]
    _require(
        np.allclose(child_R.sum(axis=1), R_before[:, parent], atol=1e-9),
        "children do not sum to the parent",
    )
    R_after = np.asarray(out["fit"]["responsibilities"])
    _require(
        np.allclose(R_after[:, :parent], R_before[:, :parent], atol=1e-9),
        "columns before the parent changed",
    )
    _require(
        np.allclose(
            R_after[:, parent + n_children :], R_before[:, parent + 1 :], atol=1e-9
        ),
        "columns after the parent changed",
    )
    _require(
        np.allclose(R_after.sum(axis=1), 1.0, atol=1e-9), "rows of R do not sum to 1"
    )


def check_fit_from_responsibilities_max_iter0_fixed_point() -> None:
    X = _random_embeddings(30, 8, seed=4)
    base = mppca.mppca_fit(X, k=2, sigma2=0.02, seed=4, max_iter=15)
    R = base.responsibilities
    a = mppca.fit_from_responsibilities(X, R, sigma2=0.02, seed=4, max_iter=0)
    b = mppca.fit_from_responsibilities(
        X, a.responsibilities, sigma2=0.02, seed=4, max_iter=0
    )
    _require(np.array_equal(a.responsibilities, R), "R changed")
    _require(
        np.array_equal(a.responsibilities, b.responsibilities),
        "R changed on the second pass",
    )
    _require(np.allclose(a.means, b.means, atol=1e-12), "means changed")
    _require(np.allclose(a.pi, b.pi, atol=1e-12), "pi changed")
    for ca, cb in zip(a.components, b.components, strict=True):
        _require(np.allclose(ca.mu, cb.mu, atol=1e-12), "component mu changed")
        _require(np.allclose(ca.U_q, cb.U_q, atol=1e-12), "component U_q changed")


CHECKS: Mapping[str, Callable[[], None]] = {
    **{
        f"row_stochastic_and_pi_mean[k={k},seed={seed}]": partial(
            check_row_stochastic_and_pi_mean, seed=seed, k=k
        )
        for k in (1, 2, 3)
        for seed in (0, 1, 11)
    },
    "em_ll_nondecreasing": check_em_ll_nondecreasing,
    "seed_determinism_bitwise": check_seed_determinism_bitwise,
    "k1_matches_weighted_ppca_subspace": check_k1_matches_weighted_ppca_subspace,
    "propose_split_mass_conservation": check_propose_split_mass_conservation,
    "fit_from_responsibilities_max_iter0_fixed_point": (
        check_fit_from_responsibilities_max_iter0_fixed_point
    ),
}
